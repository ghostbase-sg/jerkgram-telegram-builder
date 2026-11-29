import Foundation
import CryptoKit
import Postbox
import SwiftSignalKit

enum JerkgramArchivePostbox {
    private static let collection = applicationSpecificItemCacheCollectionId(41)
    private static let mediaCollection = applicationSpecificItemCacheCollectionId(42)
    private static let maximumPeers = 32
    private static let catalog = ItemCacheEntryId(collectionId: collection, key: ValueBoxKey("retention"))

    private struct PeerRetention: Codable {
        let peer: Int64
        let lastCapture: Int64
    }

    static func now() -> Int64 {
        return Int64(Date().timeIntervalSince1970)
    }

    private static func entry(_ peer: Int64) -> ItemCacheEntryId {
        let key = ValueBoxKey(length: 8)
        key.setInt64(0, value: peer)
        return ItemCacheEntryId(collectionId: self.collection, key: key)
    }

    private static func blob(_ peer: Int64, _ record: JerkgramArchivedMessage) -> ItemCacheEntryId {
        let key = ValueBoxKey(length: 16)
        key.setInt64(0, value: peer)
        key.setInt32(8, value: record.namespace)
        key.setInt32(12, value: record.id)
        return ItemCacheEntryId(collectionId: self.mediaCollection, key: key)
    }

    static func read(_ transaction: Transaction, peer: Int64) -> JerkgramMessageArchive {
        return transaction.retrieveItemCacheEntry(id: self.entry(peer))?.get(JerkgramMessageArchive.self) ?? JerkgramMessageArchive()
    }

    static func media(_ transaction: Transaction, peer: Int64, record: JerkgramArchivedMessage) -> Data? {
        guard record.kind == .deletion, record.media != nil else { return nil }
        return transaction.retrieveItemCacheEntry(id: self.blob(peer, record))?.data
    }

    static func append(_ transaction: Transaction, peer: Int64, archive: inout JerkgramMessageArchive, record: JerkgramArchivedMessage, media: Data?, now: Int64) -> Bool {
        let before = archive.records
        archive.prune(now: now)
        let inserted = record.timestamp > now - JerkgramMessageArchive.retention && archive.insert(record)
        guard archive.records != before, let entry = CodableEntry(archive) else { return false }
        for expired in before where expired.media != nil && !archive.records.contains(where: { $0.matches(expired) }) {
            transaction.removeItemCacheEntry(id: self.blob(peer, expired))
        }
        if inserted, let media, archive.records.contains(record) {
            transaction.putItemCacheEntry(id: self.blob(peer, record), entry: CodableEntry(data: media))
        }
        transaction.putItemCacheEntry(id: self.entry(peer), entry: entry)
        return inserted
    }

    static func updateRetention(_ transaction: Transaction, peers: Set<Int64>, now: Int64) {
        guard !peers.isEmpty else { return }
        var catalog = transaction.retrieveItemCacheEntry(id: self.catalog)?.get([PeerRetention].self) ?? []
        catalog.removeAll { peers.contains($0.peer) }
        for peer in peers.sorted() {
            catalog.append(PeerRetention(peer: peer, lastCapture: now))
        }
        let expired = catalog.filter { $0.lastCapture <= now - JerkgramMessageArchive.retention }
        catalog.removeAll { $0.lastCapture <= now - JerkgramMessageArchive.retention }
        let overflow = max(0, catalog.count - self.maximumPeers)
        for record in expired + Array(catalog.prefix(overflow)) {
            let old = self.read(transaction, peer: record.peer)
            for archived in old.records where archived.media != nil {
                transaction.removeItemCacheEntry(id: self.blob(record.peer, archived))
            }
            transaction.removeItemCacheEntry(id: self.entry(record.peer))
        }
        catalog.removeFirst(overflow)
        if let updated = CodableEntry(catalog) {
            transaction.putItemCacheEntry(id: self.catalog, entry: updated)
        }
    }
}

/// Owned by one verified replay transaction. It runs before Telegram removes
/// its original rows and cached media.
final class JerkgramReplayCapture {
    private let settings: JerkgramPrivacySettings
    private let now = JerkgramArchivePostbox.now()
    private var archives: [Int64: JerkgramMessageArchive] = [:]
    private var changedPeers = Set<Int64>()
    private var mediaBudget = 8 * JerkgramMessageArchive.maximumMediaBytes

    init?(_ settings: JerkgramPrivacySettings?) {
        guard let settings, settings[.archiveDeleted] || settings[.archiveEdits] else { return nil }
        self.settings = settings
    }

    var savesDeletions: Bool { return self.settings[.archiveDeleted] }
    var savesEdits: Bool { return self.settings[.archiveEdits] }

    func capture(_ message: Message, kind: JerkgramArchivedMessage.Kind, transaction: Transaction, mediaBox: MediaBox) {
        guard message.id.namespace == Namespaces.Message.Cloud, message.id.peerId.namespace != Namespaces.Peer.SecretChat,
              !message.isCopyProtected(),
              !message.attributes.contains(where: { $0 is AutoclearTimeoutMessageAttribute || $0 is AutoremoveTimeoutMessageAttribute }),
              !message.media.contains(where: { $0 is TelegramMediaAction }) else { return }

        let peer = message.id.peerId.toInt64()
        var archive = self.archives[peer] ?? JerkgramArchivePostbox.read(transaction, peer: peer)
        let retained = archive.records.filter { $0.timestamp > self.now - JerkgramMessageArchive.retention }
        var record = JerkgramArchivedMessage(namespace: message.id.namespace, id: message.id.id, thread: message.threadId,
            sender: message.author?.id.toInt64(), kind: kind, timestamp: self.now,
            revision: kind == .edit ? message.editedTime : nil, text: JerkgramMessageArchive.boundedText(message.text), media: nil)
        if kind == .edit {
            let entities = message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            var hash = SHA256()
            if let data = try? encoder.encode(entities) {
                hash.update(data: data)
            }
            for medium in message.media {
                let encoder = PostboxEncoder()
                encoder.encodeRootObject(medium)
                hash.update(data: encoder.makeData())
            }
            record.contentSignature = Data(hash.finalize())
        }
        guard !retained.contains(where: { $0.matches(record) }) else { return }
        var data: Data?
        if kind == .deletion, self.mediaBudget > 0,
           retained.filter({ $0.media != nil }).count < JerkgramMessageArchive.maximumMedia,
           let resource = Self.completeMediaResource(message),
           let path = mediaBox.completedResourcePath(resource.resource),
           let handle = try? FileHandle(forReadingFrom: URL(fileURLWithPath: path)) {
            defer { try? handle.close() }
            let limit = min(self.mediaBudget, JerkgramMessageArchive.maximumMediaBytes)
            if let length = try? handle.seekToEnd(), length > 0, length <= UInt64(limit),
               (try? handle.seek(toOffset: 0)) != nil {
                self.mediaBudget -= Int(length)
                if let bytes = try? handle.read(upToCount: Int(length)), bytes.count == Int(length) {
                    data = bytes
                }
            }
            if data != nil {
                record = JerkgramArchivedMessage(namespace: record.namespace, id: record.id, thread: record.thread,
                    sender: record.sender, kind: record.kind, timestamp: record.timestamp, revision: record.revision,
                    text: record.text, media: resource.mimeType)
            }
        }
        if JerkgramArchivePostbox.append(transaction, peer: peer, archive: &archive, record: record, media: data, now: self.now) {
            self.changedPeers.insert(peer)
        }
        self.archives[peer] = archive
    }

    func finish(_ transaction: Transaction) {
        JerkgramArchivePostbox.updateRetention(transaction, peers: self.changedPeers, now: self.now)
    }

    private static func completeMediaResource(_ message: Message) -> (resource: MediaResource, mimeType: String)? {
        for media in message.media {
            if let file = media as? TelegramMediaFile {
                return (file.resource, file.mimeType)
            }
            if let image = media as? TelegramMediaImage, let representation = image.representations.last {
                return (representation.resource, "image/jpeg")
            }
        }
        return nil
    }
}

public extension Account {
    var jerkgramShowsDeletedMessages: Bool {
        return !self.supplementary && self.jerkgramPrivacy.snapshot?[.showArchivedDeleted] == true
    }

    var jerkgramShowsEditHistory: Bool {
        return !self.supplementary && self.jerkgramPrivacy.snapshot?[.showArchivedEdits] == true
    }

    var jerkgramQuotesDeletedMessages: Bool {
        return !self.supplementary && self.jerkgramPrivacy.snapshot?[.portableReply] == true
    }

    func jerkgramArchivedMessages(peerId: PeerId, threadId: Int64?, messageId: MessageId? = nil) -> Signal<[JerkgramArchivedMessage], NoError> {
        guard !self.supplementary, let settings = self.jerkgramPrivacy.snapshot,
              settings[.showArchivedDeleted] || settings[.showArchivedEdits] else { return .single([]) }
        return self.postbox.transaction { transaction in
            guard let settings = self.jerkgramPrivacy.snapshot, let peer = transaction.getPeer(peerId),
                  !EnginePeer(peer).isCopyProtectionEnabled else { return [] }
            let cutoff = JerkgramArchivePostbox.now() - JerkgramMessageArchive.retention
            return JerkgramArchivePostbox.read(transaction, peer: peerId.toInt64()).records.reversed().filter { record in
                record.timestamp > cutoff && (threadId == nil || threadId == record.thread)
                    && (messageId == nil || (messageId?.id == record.id && messageId?.namespace == record.namespace))
                    && settings[record.kind == .deletion ? .showArchivedDeleted : .showArchivedEdits]
            }
        }
    }

    func jerkgramArchivedMedia(peerId: PeerId, record: JerkgramArchivedMessage) -> Signal<Data?, NoError> {
        guard !self.supplementary else { return .single(nil) }
        return self.postbox.transaction { transaction -> Data? in
            let peer = peerId.toInt64()
            guard self.jerkgramPrivacy.snapshot?[.showArchivedDeleted] == true,
                  let currentPeer = transaction.getPeer(peerId), !EnginePeer(currentPeer).isCopyProtectionEnabled,
                  JerkgramArchivePostbox.read(transaction, peer: peer).deleted(namespace: record.namespace, id: record.id,
                    thread: record.thread, now: JerkgramArchivePostbox.now()) == record else { return nil }
            return JerkgramArchivePostbox.media(transaction, peer: peer, record: record)
        }
    }

    /// Reads the verified events JSONL payload of a legacy export. The source
    /// bytes are caller-owned and never modified. Archive package validation
    /// and selection of a source file belong to the import UI.
    func importJerkgramLegacyEvents(_ data: Data) throws -> Signal<Int, NoError> {
        guard !self.supplementary, !self.testingEnvironment else { return .single(0) }
        let events = try JerkgramLegacyArchive.decode(data, account: self.peerId.toInt64())
        return self.postbox.transaction { transaction in
            guard self.jerkgramPrivacy.snapshot != nil else { return 0 }
            let now = JerkgramArchivePostbox.now()
            var archives: [Int64: JerkgramMessageArchive] = [:]
            var peers = Set<Int64>()
            var result = 0
            for (peer, record) in events {
                guard record.namespace == Namespaces.Message.Cloud, PeerId(peer).namespace != Namespaces.Peer.SecretChat,
                      record.timestamp <= now, record.timestamp > now - JerkgramMessageArchive.retention else { continue }
                var archive = archives[peer] ?? JerkgramArchivePostbox.read(transaction, peer: peer)
                if JerkgramArchivePostbox.append(transaction, peer: peer, archive: &archive, record: record, media: nil, now: now) {
                    peers.insert(peer)
                    result += 1
                }
                archives[peer] = archive
            }
            JerkgramArchivePostbox.updateRetention(transaction, peers: peers, now: now)
            return result
        }
    }
}
