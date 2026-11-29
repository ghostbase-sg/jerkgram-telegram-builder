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
    public let media: String?
    var contentSignature: Data? = nil

    func matches(_ other: Self) -> Bool {
        guard self.namespace == other.namespace, self.id == other.id, self.kind == other.kind else { return false }
        return self.kind == .deletion || (self.revision == other.revision && self.text == other.text && self.contentSignature == other.contentSignature)
    }
}

struct JerkgramMessageArchive: Codable, Equatable {
    static let retention: Int64 = 30 * 24 * 60 * 60
    static let maximumRecords = 64
    static let maximumMedia = 4
    static let maximumMediaBytes = 1024 * 1024

    private(set) var records: [JerkgramArchivedMessage] = []

    @discardableResult
    mutating func insert(_ record: JerkgramArchivedMessage) -> Bool {
        guard !self.records.contains(where: { $0.matches(record) }) else { return false }
        self.records.append(record)
        self.records.sort { $0.timestamp < $1.timestamp }
        if self.records.count > Self.maximumRecords {
            self.records.removeFirst(self.records.count - Self.maximumRecords)
        }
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

    static func boundedText(_ text: String) -> String {
        return String(decoding: text.utf8.prefix(8192), as: UTF8.self)
    }

    static func portableReply(text: String, quoted: String) -> String? {
        let quote = String(quoted.prefix(160))
        guard !quote.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
        let result = text + (text.isEmpty ? "↪ " : "\n\n↪ ") + quote
        guard result.utf16.count <= 4096 else { return nil }
        return result
    }
}

enum JerkgramLegacyArchive {
    enum Failure: Error {
        case size
        case account
        case schema
    }

    private struct Event: Decodable {
        struct Payload: Decodable {
            let text: String?
            let previousText: String?
        }

        let schemaVersion: Int
        let accountPeerId: Int64
        let chatPeerId: Int64
        let kind: String
        let messageNamespace: Int32?
        let messageId: Int32?
        let senderPeerId: Int64?
        let observedAtMs: Int64
        let payload: Payload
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
            guard event.schemaVersion == 1 else { throw Failure.schema }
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
            let time = event.observedAtMs / 1000
            let revision = kind == .edit ? Int32(clamping: time) : nil
            return (event.chatPeerId, JerkgramArchivedMessage(namespace: namespace, id: id, thread: nil, sender: event.senderPeerId,
                kind: kind, timestamp: time, revision: revision, text: JerkgramMessageArchive.boundedText(text), media: nil))
        }
    }
}
