public enum JerkgramPrivacySetting: String, CaseIterable {
    case readMessages = "GhostMode.ReadMessages"
    case typing = "GhostMode.TypingActions"
    case recording = "GhostMode.HideRecording"
    case uploading = "GhostMode.HideUploading"
    case stickers = "GhostMode.HideStickerActivity"
    case games = "GhostMode.HideGameActivity"
    case emoji = "GhostMode.HideEmojiActivity"
    case online = "GhostMode.Presence"
    case scheduledSend = "GhostMode.ScheduledSend"
    case blockedMessages = "Messages.HideBlockedMessages"
    case blockedReactions = "Messages.HideBlockedReactions"

    var defaultValue: Bool {
        return self == .blockedMessages || self == .blockedReactions
    }
}

public struct JerkgramPrivacySettings: Codable, Equatable {
    private var overrides: [String: Bool] = [:]

    public init() {}

    public subscript(setting: JerkgramPrivacySetting) -> Bool {
        get { return self.overrides[setting.rawValue] ?? setting.defaultValue }
        set { self.overrides[setting.rawValue] = newValue == setting.defaultValue ? nil : newValue }
    }

    func suppressReadReceipt(isSecret: Bool) -> Bool {
        return !isSecret && self[.readMessages]
    }

    func automaticSchedule(now: Int32, isSecret: Bool, hasExplicitSchedule: Bool) -> Int32? {
        guard self[.scheduledSend], !isSecret, !hasExplicitSchedule else { return nil }
        let (timestamp, overflow) = now.addingReportingOverflow(12)
        return overflow ? nil : timestamp
    }

    static func safeLogin(enabled: Bool) -> Self {
        var settings = Self()
        let protections: [JerkgramPrivacySetting] = [.readMessages, .typing, .recording, .uploading, .stickers, .games, .emoji, .online]
        for setting in protections {
            settings[setting] = enabled
        }
        return settings
    }

    static func migrated(peerId: Int64, isTesting: Bool, safeLogin: Bool? = nil, readLegacy: (String) -> Bool?) -> Self {
        var settings = safeLogin.map { Self.safeLogin(enabled: $0) } ?? Self()
        guard !isTesting else { return settings }
        for setting in JerkgramPrivacySetting.allCases {
            let key = "jerkgram.account.\(peerId).setting.jerkgram.\(setting.rawValue)"
            if let value = readLegacy(key) {
                settings[setting] = value
            }
        }
        return settings
    }
}

struct JerkgramPrivacyLifetime {
    private(set) var snapshot: JerkgramPrivacySettings?

    init(settings: JerkgramPrivacySettings) {
        self.snapshot = settings
    }

    mutating func update(_ settings: JerkgramPrivacySettings) -> Bool {
        guard let snapshot = self.snapshot, snapshot != settings else { return false }
        self.snapshot = settings
        return true
    }

    mutating func close() {
        self.snapshot = nil
    }
}

public extension JerkgramPrivacySettings {
    func hidesBlockedMessage(author: Int64?, account: Int64, blockedAuthors: Set<Int64>) -> Bool {
        guard self[.blockedMessages], let author, author != account else { return false }
        return blockedAuthors.contains(author)
    }

    static func visibleReactionCount(total: Int32, knownBlocked: Int32, isSelected: Bool) -> Int32 {
        return Int32(clamping: max(isSelected ? 1 : 0, Int64(total) - Int64(knownBlocked)))
    }
}
