import Foundation

public enum JerkgramArchiveHistoryDuration: String, Codable, CaseIterable {
    case disabled, days7, days30, days90, forever

    public var days: Int? {
        switch self {
        case .disabled: return 0
        case .days7: return 7
        case .days30: return 30
        case .days90: return 90
        case .forever: return nil
        }
    }

    func includes(_ timestamp: Int64, now: Int64) -> Bool {
        if self == .disabled { return false }
        guard let days = self.days else { return true }
        return timestamp >= now - Int64(days) * 86_400
    }
}

public enum JerkgramArchiveMediaLimit: String, Codable, CaseIterable {
    case disabled, megabytes250, megabytes500, gigabytes1, gigabytes2, gigabytes5, unlimited

    public var bytes: Int64? {
        let mebibytes: Int64
        switch self {
        case .disabled: mebibytes = 0
        case .megabytes250: mebibytes = 250
        case .megabytes500: mebibytes = 500
        case .gigabytes1: mebibytes = 1024
        case .gigabytes2: mebibytes = 2048
        case .gigabytes5: mebibytes = 5120
        case .unlimited: return nil
        }
        return mebibytes * 1_048_576
    }

    func admits(_ size: Int64, retained: Int64) -> Bool {
        guard size > 0 else { return false }
        guard let budget = self.bytes else { return true }
        return retained <= budget && size <= budget - retained
    }
}

public struct JerkgramArchiveRetention: Codable, Equatable {
    public struct Policy: Codable, Equatable {
        public var history: JerkgramArchiveHistoryDuration = .days30
        public var media: JerkgramArchiveMediaLimit = .gigabytes1
    }

    public struct Override: Codable, Equatable {
        public var capture: Bool?
        public var history: JerkgramArchiveHistoryDuration?
        public var media: JerkgramArchiveMediaLimit?

        public init(capture: Bool? = nil, history: JerkgramArchiveHistoryDuration? = nil, media: JerkgramArchiveMediaLimit? = nil) {
            self.capture = capture
            self.history = history
            self.media = media
        }
    }

    public var account = Policy()
    public var overrides: [String: Override] = [:]

    public init() {}

    private enum CodingKeys: String, CodingKey { case history, media, chats }

    private struct StoredChatOverride: Codable {
        let peer: String
        let capture: Bool?
        let history: String?
        let media: String?
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        let history = try container.decode(String.self, forKey: .history)
        let media = try container.decode(String.self, forKey: .media)
        guard let duration = JerkgramArchiveHistoryDuration(rawValue: history),
              let limit = JerkgramArchiveMediaLimit(rawValue: media) else {
            throw DecodingError.dataCorrupted(.init(codingPath: container.codingPath, debugDescription: "Invalid account retention policy"))
        }
        self.account = Policy(history: duration, media: limit)
        for chat in try container.decodeIfPresent([StoredChatOverride].self, forKey: .chats) ?? [] {
            let history = chat.history.flatMap(JerkgramArchiveHistoryDuration.init(rawValue:))
            let media = chat.media.flatMap(JerkgramArchiveMediaLimit.init(rawValue:))
            guard self.overrides[chat.peer] == nil,
                  chat.history == nil || history != nil,
                  chat.media == nil || media != nil else {
                throw DecodingError.dataCorrupted(.init(codingPath: container.codingPath, debugDescription: "Invalid chat retention override"))
            }
            self.overrides[chat.peer] = Override(capture: chat.capture, history: history, media: media)
        }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(self.account.history.rawValue, forKey: .history)
        try container.encode(self.account.media.rawValue, forKey: .media)
        if !self.overrides.isEmpty {
            let chats = self.overrides.sorted { $0.key < $1.key }.map { peer, value in
                StoredChatOverride(peer: peer, capture: value.capture, history: value.history?.rawValue, media: value.media?.rawValue)
            }
            try container.encode(chats, forKey: .chats)
        }
    }

    func policy(for peer: Int64) -> Policy {
        let override = self.overrides[String(peer)]
        return Policy(history: override?.history ?? self.account.history, media: override?.media ?? self.account.media)
    }

    func captureEnabled(for peer: Int64) -> Bool {
        return self.overrides[String(peer)]?.capture ?? true
    }
}

extension JerkgramArchiveRetention {
    private struct Legacy: Decodable {
        struct Defaults: Decodable {
            let historyDuration: JerkgramArchiveHistoryDuration
            let mediaByteLimit: JerkgramArchiveMediaLimit
        }
        struct Chat: Decodable {
            let chatPeerId: Int64
            let captureEnabled: Bool?
            let historyDuration: JerkgramArchiveHistoryDuration?
            let mediaByteLimit: JerkgramArchiveMediaLimit?
        }
        let schemaVersion: Int
        let accountPeerId: Int64
        let accountPolicy: Defaults
        let chatOverrides: [Chat]
    }

    static func decodeLegacy(_ bytes: Data, account: Int64) throws -> Self {
        let legacy = try JSONDecoder().decode(Legacy.self, from: bytes)
        guard legacy.schemaVersion == 1, legacy.accountPeerId == account else { throw CocoaError(.fileReadCorruptFile) }
        var result = Self()
        result.account = Policy(history: legacy.accountPolicy.historyDuration, media: legacy.accountPolicy.mediaByteLimit)
        for chat in legacy.chatOverrides {
            let key = String(chat.chatPeerId)
            guard result.overrides[key] == nil else { throw CocoaError(.fileReadCorruptFile) }
            result.overrides[key] = Override(capture: chat.captureEnabled, history: chat.historyDuration, media: chat.mediaByteLimit)
        }
        return result
    }
}
