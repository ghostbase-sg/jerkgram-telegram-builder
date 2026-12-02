import Foundation

public struct JerkgramArchivedMessage: Codable, Equatable {
    public enum Kind: String, Codable {
        case deletion
        case edit
    }

    public let namespace: Int32
    public let id: Int32
    public let thread: Int64?
    public let sender: Int64?
    public let kind: Kind
    public var timestamp: Int64
    let revision: Int32?
    public let text: String
    public var media: String?
    public var textEntities: Data? = nil
    var contentSignature: Data? = nil
    var retainedFile: String? = nil
    var retainedBytes: Int64? = nil
    // JSONL carries metadata only. An imported file reference never owns local storage.
    var importedMediaReference: Bool? = nil
    var legacyEventId: String? = nil
    var legacyObservedAtMs: Int64? = nil
    public var originalTimestamp: Int32? = nil
    public var originalStableId: UInt32? = nil
    public var mediaOmission: MediaOmission? = nil

    public enum MediaOmission: String, Codable {
        case notCached, budget, cannotRetain
    }

    func matches(_ other: Self) -> Bool {
        guard self.namespace == other.namespace, self.id == other.id, self.kind == other.kind else { return false }
        return self.kind == .deletion || (self.revision == other.revision && self.text == other.text && self.contentSignature == other.contentSignature
            && self.legacyEventId == other.legacyEventId && self.legacyObservedAtMs == other.legacyObservedAtMs)
    }
}

// Keep JSONL's field names and values while using keyed primitives in Postbox.
extension JerkgramArchivedMessage {
    private enum CodingKeys: String, CodingKey {
        case namespace, id, thread, sender, kind, timestamp, revision, text, media, textEntities
        case contentSignature, retainedFile, retainedBytes, importedMediaReference, legacyEventId
        case legacyObservedAtMs, originalTimestamp, originalStableId, mediaOmission
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        self.namespace = try container.decode(Int32.self, forKey: .namespace)
        self.id = try container.decode(Int32.self, forKey: .id)
        self.thread = try container.decodeIfPresent(Int64.self, forKey: .thread)
        self.sender = try container.decodeIfPresent(Int64.self, forKey: .sender)
        let rawKind = try container.decode(String.self, forKey: .kind)
        guard let kind = Kind(rawValue: rawKind) else {
            throw DecodingError.dataCorruptedError(forKey: .kind, in: container, debugDescription: "Unknown archive event kind")
        }
        self.kind = kind
        self.timestamp = try container.decode(Int64.self, forKey: .timestamp)
        self.revision = try container.decodeIfPresent(Int32.self, forKey: .revision)
        self.text = try container.decode(String.self, forKey: .text)
        self.media = try container.decodeIfPresent(String.self, forKey: .media)
        self.textEntities = try container.decodeIfPresent(Data.self, forKey: .textEntities)
        self.contentSignature = try container.decodeIfPresent(Data.self, forKey: .contentSignature)
        self.retainedFile = try container.decodeIfPresent(String.self, forKey: .retainedFile)
        self.retainedBytes = try container.decodeIfPresent(Int64.self, forKey: .retainedBytes)
        self.importedMediaReference = try container.decodeIfPresent(Bool.self, forKey: .importedMediaReference)
        self.legacyEventId = try container.decodeIfPresent(String.self, forKey: .legacyEventId)
        self.legacyObservedAtMs = try container.decodeIfPresent(Int64.self, forKey: .legacyObservedAtMs)
        self.originalTimestamp = try container.decodeIfPresent(Int32.self, forKey: .originalTimestamp)
        if let stableId = try container.decodeIfPresent(Int64.self, forKey: .originalStableId) {
            guard let value = UInt32(exactly: stableId) else {
                throw DecodingError.dataCorruptedError(forKey: .originalStableId, in: container, debugDescription: "Invalid originalStableId")
            }
            self.originalStableId = value
        }
        if let rawOmission = try container.decodeIfPresent(String.self, forKey: .mediaOmission) {
            guard let value = MediaOmission(rawValue: rawOmission) else {
                throw DecodingError.dataCorruptedError(forKey: .mediaOmission, in: container, debugDescription: "Invalid mediaOmission")
            }
            self.mediaOmission = value
        }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(self.namespace, forKey: .namespace)
        try container.encode(self.id, forKey: .id)
        try container.encodeIfPresent(self.thread, forKey: .thread)
        try container.encodeIfPresent(self.sender, forKey: .sender)
        try container.encode(self.kind.rawValue, forKey: .kind)
        try container.encode(self.timestamp, forKey: .timestamp)
        try container.encodeIfPresent(self.revision, forKey: .revision)
        try container.encode(self.text, forKey: .text)
        try container.encodeIfPresent(self.media, forKey: .media)
        try container.encodeIfPresent(self.textEntities, forKey: .textEntities)
        try container.encodeIfPresent(self.contentSignature, forKey: .contentSignature)
        try container.encodeIfPresent(self.retainedFile, forKey: .retainedFile)
        try container.encodeIfPresent(self.retainedBytes, forKey: .retainedBytes)
        try container.encodeIfPresent(self.importedMediaReference, forKey: .importedMediaReference)
        try container.encodeIfPresent(self.legacyEventId, forKey: .legacyEventId)
        try container.encodeIfPresent(self.legacyObservedAtMs, forKey: .legacyObservedAtMs)
        try container.encodeIfPresent(self.originalTimestamp, forKey: .originalTimestamp)
        try container.encodeIfPresent(self.originalStableId.map(Int64.init), forKey: .originalStableId)
        try container.encodeIfPresent(self.mediaOmission?.rawValue, forKey: .mediaOmission)
    }
}

struct JerkgramArchiveScalar: Codable {
    let value: Int64
}

struct JerkgramMessageArchive: Codable, Equatable {
    static let retention: Int64 = 30 * 24 * 60 * 60
    private(set) var records: [JerkgramArchivedMessage] = []

    @discardableResult
    mutating func insert(_ record: JerkgramArchivedMessage) -> Bool {
        guard !self.records.contains(where: { $0.matches(record) }) else { return false }
        self.records.append(record)
        self.records.sort { $0.timestamp < $1.timestamp }
        return true
    }

    mutating func prune(now: Int64) {
        self.records.removeAll { $0.timestamp <= now - Self.retention }
    }

    func deleted(namespace: Int32, id: Int32, thread: Int64?, now: Int64) -> JerkgramArchivedMessage? {
        self.records.last { record in
            record.kind == .deletion && record.id == id && record.namespace == namespace
                && record.thread == thread && record.timestamp > now - Self.retention
        }
    }

    static func portableReply(text: String, quoted: String, maximumUTF16: Int = 4096) -> String? {
        return self.portableReplySuffix(draftLength: text.utf16.count, quoted: quoted, maximumUTF16: maximumUTF16).map { text + $0.text }
    }

    static func portableReplySuffix(draftLength: Int, quoted: String, maximumUTF16: Int) -> (text: String, markerLength: Int)? {
        let marker = draftLength == 0 ? "↪ " : "\n\n↪ "
        var remaining = maximumUTF16 - draftLength - marker.utf16.count
        guard remaining > 0 else { return nil }
        var quote = ""
        for character in quoted.prefix(160) {
            let fragment = String(character)
            let length = fragment.utf16.count
            guard length <= remaining else { break }
            quote.append(character)
            remaining -= length
        }
        guard !quote.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
        return (marker + quote, marker.utf16.count)
    }
}

enum JerkgramLegacyArchive {
    enum Failure: Error {
        case size
        case account
        case schema
    }

    private struct Event: Codable {
        struct Payload: Codable {
            let text: String?
            let previousText: String?
            var metadata: [String: String]? = nil
        }

        let schemaVersion: Int
        let accountPeerId: Int64
        let chatPeerId: Int64
        var eventId: String?
        var sequence: Int64?
        let kind: String
        let messageNamespace: Int32?
        let messageId: Int32?
        let senderPeerId: Int64?
        let observedAtMs: Int64
        let payload: Payload
        var nextRecord: JerkgramArchivedMessage? = nil
    }

    static func encode(_ record: JerkgramArchivedMessage, account: Int64, peer: Int64, id: String) throws -> Data {
        let encoder = JSONEncoder()
        let payload = Event.Payload(text: record.kind == .deletion ? record.text : nil,
                                    previousText: record.kind == .edit ? record.text : nil,
                                    metadata: record.thread.map { ["threadId": String($0)] } ?? [:])
        let (timestamp, overflow) = record.timestamp.multipliedReportingOverflow(by: 1000)
        guard !overflow else { throw Failure.size }
        var data = try encoder.encode(Event(schemaVersion: 2, accountPeerId: account, chatPeerId: peer,
            eventId: record.legacyEventId ?? id, sequence: record.timestamp, kind: record.kind == .deletion ? "deletedMessage" : "editedMessage",
            messageNamespace: record.namespace, messageId: record.id, senderPeerId: record.sender,
            observedAtMs: record.legacyObservedAtMs ?? timestamp, payload: payload, nextRecord: record))
        data.append(10)
        return data
    }

    static func decode(_ data: Data, account: Int64) throws -> [(peer: Int64, record: JerkgramArchivedMessage)] {
        guard data.count <= 4 * 1024 * 1024 else { throw Failure.size }
        let decoder = JSONDecoder()
        let events: [Event]
        if data.first(where: { $0 != 9 && $0 != 10 && $0 != 13 && $0 != 32 }) == 91 {
            events = try decoder.decode([Event].self, from: data)
        } else {
            events = try data.split(separator: 10).map { line in
                try decoder.decode(Event.self, from: Data(line))
            }
        }
        return try events.compactMap { event in
            guard event.schemaVersion == 1 || event.schemaVersion == 2 else { throw Failure.schema }
            guard event.accountPeerId == account else { throw Failure.account }
            guard event.observedAtMs > 0, let id = event.messageId, let namespace = event.messageNamespace else { return nil }
            let kind: JerkgramArchivedMessage.Kind
            let text: String
            switch event.kind {
            case "deletedMessage":
                kind = .deletion
                text = event.payload.text ?? ""
            case "editedMessage":
                kind = .edit
                text = event.payload.previousText ?? event.payload.text ?? ""
            default:
                return nil
            }
            if event.schemaVersion == 2 {
                guard let record = event.nextRecord, record.id == id, record.namespace == namespace,
                      record.kind == kind, record.sender == event.senderPeerId, record.timestamp == event.observedAtMs / 1000 else { throw Failure.schema }
                return (event.chatPeerId, record)
            }
            let time = event.observedAtMs / 1000
            let revision = kind == .edit ? Int32(clamping: time) : nil
            var record = JerkgramArchivedMessage(namespace: namespace, id: id, thread: event.payload.metadata?["threadId"].flatMap(Int64.init), sender: event.senderPeerId,
                kind: kind, timestamp: time, revision: revision, text: text, media: nil)
            record.legacyEventId = event.eventId
            record.legacyObservedAtMs = event.observedAtMs
            return (event.chatPeerId, record)
        }
    }
}

/// Frames JSONL in bounded batches. The caller validates the entire immutable
/// copy first, then imports a second pass without loading the full file.
final class JerkgramArchiveJSONLinesReader {
    private let handle: FileHandle
    private var pending = Data()
    private var eof = false
    private static let chunk = 64 * 1024
    private static let frameLimit = 256 * 1024

    init(url: URL) throws {
        self.handle = try FileHandle(forReadingFrom: url)
    }

    deinit {
        try? self.handle.close()
    }

    func rewind() throws {
        try self.handle.seek(toOffset: 0)
        self.pending.removeAll(keepingCapacity: true)
        self.eof = false
    }

    func nextBatch() throws -> Data? {
        while true {
            if let lastNewline = self.pending.lastIndex(of: 10) {
                let end = self.pending.index(after: lastNewline)
                let bytes = Data(self.pending[..<end])
                self.pending.removeSubrange(..<end)
                return bytes
            }
            if self.eof {
                guard !self.pending.isEmpty else { return nil }
                let bytes = self.pending
                self.pending.removeAll()
                return bytes
            }
            guard self.pending.count < Self.frameLimit else { throw JerkgramLegacyArchive.Failure.size }
            if let bytes = try self.handle.read(upToCount: Self.chunk), !bytes.isEmpty {
                self.pending.append(bytes)
            } else {
                self.eof = true
            }
        }
    }
}
