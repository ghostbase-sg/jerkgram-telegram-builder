import Foundation
import CryptoKit
import UniformTypeIdentifiers
import Postbox
import SwiftSignalKit

public enum JerkgramArchivedMediaItem {
    case file(URL)
    case bytes(Data)
}

public struct JerkgramArchivedPage {
    public let records: [JerkgramArchivedMessage]
    public let next: Data?
    public let unreadableEntries: Int
}

public extension JerkgramArchivedMessage {
    func portableReplySuffix(draftUTF16Length: Int, maximumUTF16: Int) -> (text: String, entities: [MessageTextEntity])? {
        guard let suffix = JerkgramMessageArchive.portableReplySuffix(draftLength: draftUTF16Length, quoted: self.text, maximumUTF16: maximumUTF16) else { return nil }
        let length = suffix.text.utf16.count - suffix.markerLength
        let decoded = self.textEntities.flatMap { try? JSONDecoder().decode([[MessageTextEntity]].self, from: $0) } ?? []
        let entities = decoded.joined().compactMap { entity -> MessageTextEntity? in
            // Entities that extend past the retained quote may refer to a link or a custom emoji.
            guard !entity.range.isEmpty, entity.range.lowerBound >= 0, entity.range.upperBound <= length else { return nil }
            return MessageTextEntity(range: (suffix.markerLength + entity.range.lowerBound)..<(suffix.markerLength + entity.range.upperBound), type: entity.type)
        }
        return (suffix.text, entities)
    }
}

enum JerkgramArchivePostbox {
    private static let oldCollection = applicationSpecificItemCacheCollectionId(41)
    private static let oldMediaCollection = applicationSpecificItemCacheCollectionId(42)
    private static let events = applicationSpecificItemCacheCollectionId(43)
    private static let metadata = applicationSpecificItemCacheCollectionId(44)
    private static let mediaCleanup = applicationSpecificItemCacheCollectionId(45)
    private static let eventKeySize = 53
    static let retentionKey = applicationSpecificPreferencesKey(0x4a4a)

    static func now() -> Int64 {
        return Int64(Date().timeIntervalSince1970)
    }

    static func retention(_ transaction: Transaction) -> JerkgramArchiveRetention {
        return transaction.getPreferencesEntry(key: retentionKey)?.get(JerkgramArchiveRetention.self) ?? JerkgramArchiveRetention()
    }

    static func bootstrapLegacyRetention(_ transaction: Transaction, owner: PeerId, testing: Bool, supplementary: Bool) {
        guard !testing, !supplementary, transaction.getPreferencesEntry(key: self.retentionKey) == nil,
              let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else { return }
        let peer = owner.toInt64()
        let source = documents.appendingPathComponent("Jerkgram").appendingPathComponent("accounts")
            .appendingPathComponent(String(peer)).appendingPathComponent("retention.json")
        do {
            let handle = try FileHandle(forReadingFrom: source)
            defer { try? handle.close() }
            let maxSize = 1024 * 1024
            guard let bytes = try handle.read(upToCount: maxSize + 1), bytes.count <= maxSize else {
                throw CocoaError(.fileReadTooLarge)
            }
            let configuration = try JerkgramArchiveRetention.decodeLegacy(bytes, account: peer)
            transaction.updatePreferencesEntry(key: self.retentionKey, { _ in PreferencesEntry(configuration) })
        } catch let error as CocoaError where error.code == .fileNoSuchFile || error.code == .fileReadNoSuchFile {
            transaction.updatePreferencesEntry(key: self.retentionKey, { _ in PreferencesEntry(JerkgramArchiveRetention()) })
        } catch {
            Logger.shared.log("JerkgramArchive", "Legacy retention could not be imported; source retained")
        }
    }

    private static func peerKey(_ peer: Int64) -> ValueBoxKey {
        let key = ValueBoxKey(length: 8)
        key.setInt64(0, value: peer)
        return key
    }

    private static func prefix(_ peer: Int64, kind: JerkgramArchivedMessage.Kind, message: (Int32, Int32)? = nil) -> ValueBoxKey {
        let key = ValueBoxKey(length: message == nil ? 9 : 17)
        key.setInt64(0, value: peer)
        key.setInt8(8, value: kind == .deletion ? 0 : 1)
        if let (namespace, id) = message {
            key.setInt32(9, value: namespace)
            key.setInt32(13, value: id)
        }
        return key
    }

    fileprivate static func eventKey(_ peer: Int64, _ record: JerkgramArchivedMessage) -> ItemCacheEntryId {
        let prefix = self.prefix(peer, kind: record.kind, message: (record.namespace, record.id))
        let key = ValueBoxKey(length: self.eventKeySize)
        key.setData(0, value: prefix.getData(0, length: 17))
        key.setInt32(17, value: record.kind == .edit ? (record.revision ?? 0) : 0)
        if record.kind == .edit {
            var digest = SHA256()
            digest.update(data: Data(String(record.revision ?? -1).utf8))
            digest.update(data: Data([0]))
            digest.update(data: Data(record.text.utf8))
            if let contentSignature = record.contentSignature {
                digest.update(data: contentSignature)
            }
            if let legacyId = record.legacyEventId {
                digest.update(data: Data("\0legacy-id\0".utf8))
                digest.update(data: Data(legacyId.utf8))
            } else if let observed = record.legacyObservedAtMs {
                digest.update(data: Data("\0legacy-time\0\(observed)".utf8))
            }
            key.setData(21, value: Data(digest.finalize()))
        } else {
            key.setData(21, value: Data(repeating: 0, count: 32))
        }
        return ItemCacheEntryId(collectionId: self.events, key: key)
    }

    static func deletionRevision(_ peer: Int64) -> ItemCacheEntryId {
        let key = ValueBoxKey("deletions:\(peer)")
        return ItemCacheEntryId(collectionId: self.metadata, key: key)
    }

    private static func legacyBlob(_ peer: Int64, _ record: JerkgramArchivedMessage) -> ItemCacheEntryId {
        let key = ValueBoxKey(length: 16)
        key.setInt64(0, value: peer)
        key.setInt32(8, value: record.namespace)
        key.setInt32(12, value: record.id)
        return ItemCacheEntryId(collectionId: self.oldMediaCollection, key: key)
    }

    /// The old rows remain recoverable. Copy the bounded v1 bucket once, in
    /// the same transaction as its migration marker.
    static func migrate(_ transaction: Transaction, peer: Int64) {
        let key = self.peerKey(peer)
        let marker = ItemCacheEntryId(collectionId: self.metadata, key: key)
        guard transaction.retrieveItemCacheEntry(id: marker) == nil else { return }
        let old = ItemCacheEntryId(collectionId: self.oldCollection, key: key)
        guard let entry = transaction.retrieveItemCacheEntry(id: old) else { return }
        guard let archive = entry.get(JerkgramMessageArchive.self) else {
            Logger.shared.log("JerkgramArchive", "Legacy archive bucket could not be decoded")
            return
        }
        for record in archive.records {
            _ = self.insert(transaction, peer: peer, record: record)
        }
        if let entry = CodableEntry(JerkgramArchiveScalar(value: 1)) {
            transaction.putItemCacheEntry(id: marker, entry: entry)
        }
    }

    @discardableResult
    static func insert(_ transaction: Transaction, peer: Int64, record: JerkgramArchivedMessage) -> Bool {
        let key = self.eventKey(peer, record)
        guard transaction.retrieveItemCacheEntry(id: key) == nil else { return false }
        return self.insertNew(transaction, peer: peer, record: record, key: key)
    }

    fileprivate static func insertNew(_ transaction: Transaction, peer: Int64, record: JerkgramArchivedMessage, key: ItemCacheEntryId) -> Bool {
        guard let value = CodableEntry(record) else { return false }
        transaction.putItemCacheEntry(id: key, entry: value)
        if record.kind == .deletion {
            let revision = self.deletionRevision(peer)
            let current = transaction.retrieveItemCacheEntry(id: revision)?.get(JerkgramArchiveScalar.self)?.value ?? 0
            if let next = CodableEntry(JerkgramArchiveScalar(value: current &+ 1)) {
                transaction.putItemCacheEntry(id: revision, entry: next)
            }
        }
        return true
    }

    static func page(_ transaction: Transaction, peer: Int64, kind: JerkgramArchivedMessage.Kind, message: MessageId? = nil,
                     thread: Int64?, retention: JerkgramArchiveHistoryDuration, before: Data?, limit: Int = 64) -> JerkgramArchivedPage {
        let prefix = self.prefix(peer, kind: kind, message: message.map { ($0.namespace, $0.id) })
        let cursor: ValueBoxKey?
        if let before, before.count == self.eventKeySize {
            cursor = ValueBoxKey(MemoryBuffer(data: before))
        } else {
            cursor = nil
        }
        let rows = transaction.retrieveItemCacheEntries(collectionId: self.events, prefix: prefix, before: cursor, limit: limit)
        let now = self.now()
        let decoded = rows.compactMap { $0.1.get(JerkgramArchivedMessage.self) }
        let records = decoded.filter { record in
            retention.includes(record.timestamp, now: now) && (thread == nil || record.thread == thread)
        }
        let next = rows.count == limit ? rows.last.map { $0.0.getData(0, length: $0.0.length) } : nil
        return JerkgramArchivedPage(records: records, next: next, unreadableEntries: rows.count - decoded.count)
    }

    static func deletionWindowPage(_ transaction: Transaction, peer: Int64, thread: Int64?, window: ClosedRange<Int32>, before: ValueBoxKey?) -> (records: [JerkgramArchivedMessage], next: ValueBoxKey?) {
        let prefix = self.prefix(peer, kind: .deletion)
        let upper = self.prefix(peer, kind: .deletion, message: (Namespaces.Message.Cloud, window.upperBound)).successor
        let lower = self.prefix(peer, kind: .deletion, message: (Namespaces.Message.Cloud, window.lowerBound))
        let rows = transaction.retrieveItemCacheEntries(collectionId: self.events, prefix: prefix, before: before ?? upper, after: lower, limit: 64)
        let history = self.retention(transaction).policy(for: peer).history
        let now = self.now()
        let records = rows.compactMap { $0.1.get(JerkgramArchivedMessage.self) }.filter {
            (thread == nil || $0.thread == thread) && history.includes($0.timestamp, now: now)
        }
        return (records, rows.count == 64 ? rows.last?.0 : nil)
    }

    static func purgeExpiredPage(_ transaction: Transaction, peer: Int64, kind: JerkgramArchivedMessage.Kind, before: Data?) -> (removed: Int, next: Data?) {
        let duration = self.retention(transaction).policy(for: peer).history
        guard duration != .disabled, duration != .forever else { return (0, nil) }
        let cursor = before.map { ValueBoxKey(MemoryBuffer(data: $0)) }
        let rows = transaction.retrieveItemCacheEntries(collectionId: self.events, prefix: self.prefix(peer, kind: kind), before: cursor, limit: 64)
        let now = self.now()
        var removed = 0
        for (key, entry) in rows {
            guard let record = entry.get(JerkgramArchivedMessage.self), !duration.includes(record.timestamp, now: now) else { continue }
            if record.retainedFile != nil && record.importedMediaReference != true {
                // Persist the cleanup intent before releasing the file. Old
                // v1 blobs remain in their original collection.
                transaction.putItemCacheEntry(id: ItemCacheEntryId(collectionId: self.mediaCleanup, key: key), entry: entry)
            }
            transaction.removeItemCacheEntry(id: ItemCacheEntryId(collectionId: self.events, key: key))
            removed += 1
        }
        if kind == .deletion, removed > 0,
           let marker = CodableEntry(JerkgramArchiveScalar(value: Int64.random(in: 0 ... Int64.max))) {
            transaction.putItemCacheEntry(id: self.deletionRevision(peer), entry: marker)
        }
        return (removed, rows.count == 64 ? rows.last.map { $0.0.getData(0, length: $0.0.length) } : nil)
    }

    static func releaseExpiredMedia(_ transaction: Transaction, peer: Int64, root: String, before: Data?) -> Data? {
        let cursor = before.map { ValueBoxKey(MemoryBuffer(data: $0)) }
        let rows = transaction.retrieveItemCacheEntries(collectionId: self.mediaCleanup, prefix: self.peerKey(peer), before: cursor, limit: 64)
        for (key, entry) in rows {
            guard transaction.retrieveItemCacheEntry(id: ItemCacheEntryId(collectionId: self.events, key: key)) == nil,
                  let record = entry.get(JerkgramArchivedMessage.self), let name = record.retainedFile,
                  let url = JerkgramArchiveMediaFiles.url(root: root, name: name) else { continue }
            do {
                try FileManager.default.removeItem(at: url)
            } catch let error as CocoaError where error.code == .fileNoSuchFile || error.code == .fileReadNoSuchFile {
                // The link may already have been removed before an interruption.
            } catch {
                Logger.shared.log("JerkgramArchive", "Could not release an expired media link; leaving the cleanup intent")
                continue
            }
            if let bytes = record.retainedBytes, bytes > 0 {
                self.addMediaUsage(transaction, peer: peer, bytes: -bytes)
            }
            transaction.removeItemCacheEntry(id: ItemCacheEntryId(collectionId: self.mediaCleanup, key: key))
        }
        return rows.count == 64 ? rows.last.map { $0.0.getData(0, length: $0.0.length) } : nil
    }

    static func exportPage(_ transaction: Transaction, account: Int64, peer: Int64, kind: JerkgramArchivedMessage.Kind, before: Data?) -> (Data, Data?)? {
        let prefix = self.prefix(peer, kind: kind)
        let cursor = before.map { ValueBoxKey(MemoryBuffer(data: $0)) }
        let rows = transaction.retrieveItemCacheEntries(collectionId: self.events, prefix: prefix, before: cursor, limit: 64)
        let history = self.retention(transaction).policy(for: peer).history
        let now = self.now()
        var bytes = Data()
        for (key, entry) in rows {
            guard let record = entry.get(JerkgramArchivedMessage.self) else { return nil }
            guard history.includes(record.timestamp, now: now) else { continue }
            let stableId = key.getData(0, length: key.length).map { String(format: "%02x", $0) }.joined()
            guard let line = try? JerkgramLegacyArchive.encode(record, account: account, peer: peer, id: "next-" + stableId) else { return nil }
            bytes.append(line)
        }
        return (bytes, rows.count == 64 ? rows.last.map { $0.0.getData(0, length: $0.0.length) } : nil)
    }

    static func deleted(_ transaction: Transaction, id: MessageId, thread: Int64?, now: Int64) -> JerkgramArchivedMessage? {
        let peer = id.peerId.toInt64()
        let lookup = JerkgramArchivedMessage(namespace: id.namespace, id: id.id, thread: nil, sender: nil, kind: .deletion,
            timestamp: 0, revision: nil, text: "", media: nil)
        guard let record = transaction.retrieveItemCacheEntry(id: self.eventKey(peer, lookup))?.get(JerkgramArchivedMessage.self),
              record.thread == thread, self.retention(transaction).policy(for: peer).history.includes(record.timestamp, now: now) else { return nil }
        return record
    }

    static func legacyMedia(_ transaction: Transaction, peer: Int64, record: JerkgramArchivedMessage) -> Data? {
        return transaction.retrieveItemCacheEntry(id: self.legacyBlob(peer, record))?.data
    }

    static func mediaUsage(_ transaction: Transaction, peer: Int64?) -> Int64 {
        let key = ItemCacheEntryId(collectionId: self.metadata, key: ValueBoxKey(peer.map { "media:\($0)" } ?? "media"))
        return transaction.retrieveItemCacheEntry(id: key)?.get(JerkgramArchiveScalar.self)?.value ?? 0
    }

    static func addMediaUsage(_ transaction: Transaction, peer: Int64, bytes: Int64) {
        for owner in [Int64?.none, Int64?.some(peer)] {
            let key = ItemCacheEntryId(collectionId: self.metadata, key: ValueBoxKey(owner.map { "media:\($0)" } ?? "media"))
            let (total, overflow) = self.mediaUsage(transaction, peer: owner).addingReportingOverflow(bytes)
            if let value = CodableEntry(JerkgramArchiveScalar(value: overflow ? Int64.max : max(0, total))) {
                transaction.putItemCacheEntry(id: key, entry: value)
            }
        }
    }
}

/// Created only for a transaction that may capture. Native message mutation
/// remains owned by Telegram and uses its existing transaction.
final class JerkgramReplayCapture {
    private let settings: JerkgramPrivacySettings
    private let now = JerkgramArchivePostbox.now()
    private var retention: JerkgramArchiveRetention?
    private var migrated = Set<Int64>()

    init?(_ settings: JerkgramPrivacySettings?) {
        guard let settings, settings[.archiveDeleted] || settings[.archiveEdits] else { return nil }
        self.settings = settings
    }

    var savesDeletions: Bool { return self.settings[.archiveDeleted] }
    var savesEdits: Bool { return self.settings[.archiveEdits] }

    func captureDeletions(_ ids: [MessageId], transaction: Transaction, mediaBox: MediaBox) {
        guard self.savesDeletions else { return }
        for id in ids where id.namespace == Namespaces.Message.Cloud && id.peerId.namespace != Namespaces.Peer.SecretChat {
            if let message = transaction.getMessage(id) {
                self.capture(message, kind: .deletion, transaction: transaction, mediaBox: mediaBox)
            }
        }
    }

    func capture(_ message: Message, kind: JerkgramArchivedMessage.Kind, transaction: Transaction, mediaBox: MediaBox) {
        guard message.id.namespace == Namespaces.Message.Cloud, message.id.peerId.namespace != Namespaces.Peer.SecretChat,
              !message.isCopyProtected(),
              !message.attributes.contains(where: { $0 is AutoclearTimeoutMessageAttribute || $0 is AutoremoveTimeoutMessageAttribute }),
              !message.media.contains(where: { $0 is TelegramMediaAction }) else { return }

        let peer = message.id.peerId.toInt64()
        let retention = self.retention ?? JerkgramArchivePostbox.retention(transaction)
        self.retention = retention
        let policy = retention.policy(for: peer)
        guard retention.captureEnabled(for: peer), policy.history != .disabled else { return }
        if self.migrated.insert(peer).inserted {
            JerkgramArchivePostbox.migrate(transaction, peer: peer)
        }

        var record = JerkgramArchivedMessage(namespace: message.id.namespace, id: message.id.id, thread: message.threadId,
            sender: message.author?.id.toInt64(), kind: kind, timestamp: self.now,
            revision: kind == .edit ? message.editedTime : nil, text: message.text, media: nil)
        record.originalTimestamp = message.timestamp
        record.originalStableId = message.stableId
        if kind == .edit || !message.text.isEmpty {
            let entities = message.attributes.compactMap { ($0 as? TextEntitiesMessageAttribute)?.entities }
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            record.textEntities = try? encoder.encode(entities)
            if kind == .edit {
                var hash = SHA256()
                if let data = record.textEntities {
                    hash.update(data: data)
                }
                for medium in message.media {
                    let encoder = PostboxEncoder()
                    encoder.encodeRootObject(medium)
                    hash.update(data: encoder.makeData())
                }
                record.contentSignature = Data(hash.finalize())
            }
        }
        let eventKey = JerkgramArchivePostbox.eventKey(peer, record)
        guard transaction.retrieveItemCacheEntry(id: eventKey) == nil else { return }

        var mediaSize: Int64 = 0
        if kind == .deletion, let resource = Self.completeMediaResource(message) {
            record.media = resource.mimeType
            if policy.media != .disabled, retention.account.media != .disabled,
               let path = mediaBox.completedResourcePath(resource.resource),
               let size = JerkgramArchiveMediaFiles.size(path) {
                if policy.media.admits(size, retained: JerkgramArchivePostbox.mediaUsage(transaction, peer: peer)),
                   retention.account.media.admits(size, retained: JerkgramArchivePostbox.mediaUsage(transaction, peer: nil)) {
                    let stem = "\(peer)-\(record.namespace)-\(record.id)"
                    let name = resource.fileExtension.map { stem + "." + $0 } ?? stem
                    if JerkgramArchiveMediaFiles.retain(path, root: mediaBox.basePath, name: name) {
                        record.retainedFile = name
                        record.retainedBytes = size
                        mediaSize = size
                    } else {
                        record.mediaOmission = .cannotRetain
                    }
                } else {
                    record.mediaOmission = .budget
                }
            } else {
                record.mediaOmission = policy.media == .disabled || retention.account.media == .disabled ? .budget : .notCached
            }
        }

        if JerkgramArchivePostbox.insertNew(transaction, peer: peer, record: record, key: eventKey), mediaSize > 0 {
            JerkgramArchivePostbox.addMediaUsage(transaction, peer: peer, bytes: mediaSize)
        }
    }

    private static func completeMediaResource(_ message: Message) -> (resource: MediaResource, mimeType: String, fileExtension: String?)? {
        for media in message.media {
            if let file = media as? TelegramMediaFile {
                let fromName = file.fileName.map { ($0 as NSString).pathExtension }
                let ext = JerkgramArchiveMediaFiles.safeFileExtension(fromName)
                    ?? JerkgramArchiveMediaFiles.safeFileExtension(UTType(mimeType: file.mimeType)?.preferredFilenameExtension)
                return (file.resource, file.mimeType, ext)
            }
            if let image = media as? TelegramMediaImage, let representation = image.representations.last {
                return (representation.resource, "image/jpeg", "jpg")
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

    func jerkgramArchiveRetention() -> Signal<JerkgramArchiveRetention, NoError> {
        guard !self.supplementary, self.jerkgramPrivacy.snapshot != nil else { return .complete() }
        return self.postbox.transaction { transaction in JerkgramArchivePostbox.retention(transaction) }
    }

    var jerkgramAccountArchivePolicy: Signal<JerkgramArchiveRetention.Policy?, NoError> {
        guard !self.supplementary else { return .single(nil) }
        return self.jerkgramPrivacySettings
        |> map { $0 != nil }
        |> distinctUntilChanged
        |> mapToSignal { active -> Signal<JerkgramArchiveRetention.Policy?, NoError> in
            guard active else { return .single(nil) }
            let key = JerkgramArchivePostbox.retentionKey
            return self.postbox.preferencesView(keys: [key])
            |> map { view -> JerkgramArchiveRetention.Policy? in
                return view.values[key]?.get(JerkgramArchiveRetention.self)?.account ?? JerkgramArchiveRetention().account
            }
        }
        |> distinctUntilChanged
    }

    func updateJerkgramArchiveRetention(_ edit: @escaping (inout JerkgramArchiveRetention) -> Void) -> Signal<Never, NoError> {
        guard !self.supplementary else { return .complete() }
        return self.postbox.transaction { transaction -> Void in
            guard self.jerkgramPrivacy.snapshot != nil,
                  let state = transaction.getState() as? AuthorizedAccountState,
                  state.peerId == self.peerId, state.isTestingEnvironment == self.testingEnvironment else { return }
            let current = JerkgramArchivePostbox.retention(transaction)
            var updated = current
            edit(&updated)
            guard current != updated else { return }
            transaction.updatePreferencesEntry(key: JerkgramArchivePostbox.retentionKey, { _ in PreferencesEntry(updated) })
        }
        |> ignoreValues
    }

    func jerkgramArchivedPage(peerId: PeerId, threadId: Int64?, kind: JerkgramArchivedMessage.Kind,
                              messageId: MessageId? = nil, before: Data? = nil) -> Signal<JerkgramArchivedPage, NoError> {
        let empty = JerkgramArchivedPage(records: [], next: nil, unreadableEntries: 0)
        guard !self.supplementary, messageId == nil || messageId?.peerId == peerId else { return .single(empty) }
        let setting: JerkgramPrivacySetting = kind == .deletion ? .showArchivedDeleted : .showArchivedEdits
        guard self.jerkgramPrivacy.snapshot?[setting] == true else { return .single(empty) }
        return self.postbox.transaction { transaction in
            guard self.jerkgramPrivacy.snapshot?[setting] == true,
                  let peer = transaction.getPeer(peerId), !EnginePeer(peer).isCopyProtectionEnabled else { return empty }
            let rawPeer = peerId.toInt64()
            JerkgramArchivePostbox.migrate(transaction, peer: rawPeer)
            let history = JerkgramArchivePostbox.retention(transaction).policy(for: rawPeer).history
            return JerkgramArchivePostbox.page(transaction, peer: rawPeer, kind: kind, message: messageId, thread: threadId,
                retention: history, before: before)
        }
    }

    /// Live projection for a chat history. The archive browser pages all rows;
    /// this projection holds only the recent presentation range in memory.
    func jerkgramDeletedMessageProjection(peerId: PeerId, threadId: Int64?, window: Signal<ClosedRange<Int32>?, NoError>) -> Signal<[JerkgramArchivedMessage], NoError> {
        guard !self.supplementary, peerId.namespace != Namespaces.Peer.SecretChat else { return .single([]) }
        let revision: PostboxViewKey = .cachedItem(JerkgramArchivePostbox.deletionRevision(peerId.toInt64()))
        let retention: PostboxViewKey = .preferences(keys: [JerkgramArchivePostbox.retentionKey])
        return .single([])
        |> then(self.jerkgramPrivacySettings
        |> map { $0?[.showArchivedDeleted] == true }
        |> distinctUntilChanged
        |> mapToSignal { [weak self] enabled -> Signal<[JerkgramArchivedMessage], NoError> in
            guard let self, enabled else { return .single([]) }
            return combineLatest(self.postbox.combinedView(keys: [revision, retention]), window)
            |> mapToSignal { [weak self] _, range -> Signal<[JerkgramArchivedMessage], NoError> in
                guard let self, let range else { return .single([]) }
                let rawPeer = peerId.toInt64()
                var accumulated: [JerkgramArchivedMessage] = []
                func read(before: ValueBoxKey?) -> Signal<[JerkgramArchivedMessage], NoError> {
                    return self.postbox.transaction { transaction -> (records: [JerkgramArchivedMessage], next: ValueBoxKey?) in
                        guard self.jerkgramPrivacy.snapshot?[.showArchivedDeleted] == true,
                              let peer = transaction.getPeer(peerId), !EnginePeer(peer).isCopyProtectionEnabled else { return ([], nil) }
                        if before == nil { JerkgramArchivePostbox.migrate(transaction, peer: rawPeer) }
                        return JerkgramArchivePostbox.deletionWindowPage(transaction, peer: rawPeer, thread: threadId, window: range, before: before)
                    }
                    |> mapToSignal { records, next -> Signal<[JerkgramArchivedMessage], NoError> in
                        accumulated.append(contentsOf: records)
                        guard let next else { return .single(accumulated) }
                        return read(before: next)
                    }
                }
                return read(before: nil)
            }
        }
        )
        |> distinctUntilChanged
    }

    func jerkgramArchivedMedia(peerId: PeerId, record: JerkgramArchivedMessage) -> Signal<[JerkgramArchivedMediaItem], NoError> {
        guard !self.supplementary else { return .single([]) }
        let root = self.postbox.mediaBox.basePath
        return self.postbox.transaction { transaction -> (URL?, Data?, Bool) in
            guard self.jerkgramPrivacy.snapshot?[.showArchivedDeleted] == true,
                  let currentPeer = transaction.getPeer(peerId), !EnginePeer(currentPeer).isCopyProtectionEnabled,
                  JerkgramArchivePostbox.deleted(transaction, id: MessageId(peerId: peerId, namespace: record.namespace, id: record.id),
                     thread: record.thread, now: JerkgramArchivePostbox.now()) == record else { return (nil, nil, false) }
            let policy = JerkgramArchivePostbox.retention(transaction)
            guard policy.account.media != .disabled, policy.policy(for: peerId.toInt64()).media != .disabled else { return (nil, nil, false) }
            if let name = record.retainedFile, record.importedMediaReference != true {
                return (JerkgramArchiveMediaFiles.url(root: root, name: name), nil, true)
            }
            let bytes = record.media == nil ? nil : JerkgramArchivePostbox.legacyMedia(transaction, peer: peerId.toInt64(), record: record)
            return (nil, bytes, true)
        }
        |> deliverOn(Queue.concurrentDefaultQueue())
        |> map { url, legacy, valid -> [JerkgramArchivedMediaItem] in
            guard valid else { return [] }
            if let url, JerkgramArchiveMediaFiles.size(url.path) != nil { return [.file(url)] }
            if let legacy { return [.bytes(legacy)] }
            return JerkgramArchiveMediaFiles.legacyFiles(root: root, peer: peerId.toInt64(),
                namespace: record.namespace, id: record.id).map(JerkgramArchivedMediaItem.file)
        }
    }

    func purgeExpiredJerkgramArchive(peerId: PeerId) -> Signal<Int, NoError> {
        guard !self.supplementary else { return .single(0) }
        let peer = peerId.toInt64()
        let root = self.postbox.mediaBox.basePath
        func release(before: Data?, removed: Int) -> Signal<Int, NoError> {
            return self.postbox.transaction { transaction -> Data? in
                guard self.jerkgramPrivacy.snapshot != nil else { return nil }
                return JerkgramArchivePostbox.releaseExpiredMedia(transaction, peer: peer, root: root, before: before)
            }
            |> mapToSignal { next in
                if let next { return release(before: next, removed: removed) }
                return .single(removed)
            }
        }
        func purge(kind: JerkgramArchivedMessage.Kind, before: Data?, removed: Int) -> Signal<Int, NoError> {
            return self.postbox.transaction { transaction -> (removed: Int, next: Data?) in
                guard self.jerkgramPrivacy.snapshot != nil else { return (0, nil) }
                return JerkgramArchivePostbox.purgeExpiredPage(transaction, peer: peer, kind: kind, before: before)
            }
            |> mapToSignal { page in
                let count = removed + page.removed
                if let next = page.next { return purge(kind: kind, before: next, removed: count) }
                return kind == .deletion ? purge(kind: .edit, before: nil, removed: count) : release(before: nil, removed: count)
            }
        }
        return purge(kind: .deletion, before: nil, removed: 0)
    }

    func exportJerkgramArchiveHistory(peerId: PeerId, to destination: URL) -> Signal<Bool, NoError> {
        guard !self.supplementary, self.jerkgramPrivacy.snapshot != nil else { return .single(false) }
        let queue = Queue.concurrentDefaultQueue()
        func write(kind: JerkgramArchivedMessage.Kind, before: Data?) -> Signal<Bool, NoError> {
            return self.postbox.transaction { transaction -> (Data, Data?)? in
                guard self.jerkgramPrivacy.snapshot != nil,
                      let peer = transaction.getPeer(peerId), !EnginePeer(peer).isCopyProtectionEnabled else { return nil }
                let rawPeer = peerId.toInt64()
                if before == nil { JerkgramArchivePostbox.migrate(transaction, peer: rawPeer) }
                return JerkgramArchivePostbox.exportPage(transaction, account: self.peerId.toInt64(), peer: rawPeer, kind: kind, before: before)
            }
            |> deliverOn(queue)
            |> mapToSignal { page -> Signal<Bool, NoError> in
                guard let (data, next) = page, let handle = try? FileHandle(forWritingTo: destination) else { return .single(false) }
                do {
                    _ = try handle.seekToEnd()
                    try handle.write(contentsOf: data)
                    try handle.close()
                } catch {
                    try? handle.close()
                    return .single(false)
                }
                if let next { return write(kind: kind, before: next) }
                return kind == .deletion ? write(kind: .edit, before: nil) : .single(true)
            }
        }
        return write(kind: .deletion, before: nil)
    }

    func importJerkgramArchiveJSONLines(from copy: URL) -> Signal<Int?, NoError> {
        guard !self.supplementary, !self.testingEnvironment else { return .single(nil) }
        let queue = Queue.concurrentDefaultQueue()
        return deferred {
            do {
                let reader = try JerkgramArchiveJSONLinesReader(url: copy)
                let owner = self.peerId.toInt64()
                while let batch = try reader.nextBatch() {
                    _ = try JerkgramLegacyArchive.decode(batch, account: owner)
                }
                try reader.rewind()
                func apply(count: Int) -> Signal<Int?, NoError> {
                    do {
                        guard self.jerkgramPrivacy.snapshot != nil else { return .single(nil) }
                        guard let batch = try reader.nextBatch() else { return .single(count) }
                        return try self.importJerkgramLegacyEvents(batch)
                        |> deliverOn(queue)
                        |> mapToSignal { added in apply(count: count + added) }
                    } catch {
                        return .single(nil)
                    }
                }
                return apply(count: 0)
            } catch {
                return .single(nil)
            }
        }
        |> runOn(queue)
    }

    func importJerkgramLegacyEvents(_ data: Data) throws -> Signal<Int, NoError> {
        guard !self.supplementary, !self.testingEnvironment else { return .single(0) }
        let events = try JerkgramLegacyArchive.decode(data, account: self.peerId.toInt64())
        return self.postbox.transaction { transaction in
            guard self.jerkgramPrivacy.snapshot != nil else { return 0 }
            var peers = Set<Int64>()
            var result = 0
            for (peer, var record) in events {
                guard record.namespace == Namespaces.Message.Cloud, PeerId(peer).namespace != Namespaces.Peer.SecretChat else { continue }
                if peers.insert(peer).inserted {
                    JerkgramArchivePostbox.migrate(transaction, peer: peer)
                }
                if record.retainedFile != nil { record.importedMediaReference = true }
                if JerkgramArchivePostbox.insert(transaction, peer: peer, record: record) { result += 1 }
            }
            return result
        }
    }
}
