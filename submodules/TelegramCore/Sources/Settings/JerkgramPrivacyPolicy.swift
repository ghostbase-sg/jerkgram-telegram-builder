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

    case archiveDeleted = "Messages.SaveDeleted"
    case showArchivedDeleted = "Messages.ShowDeleted"
    case archiveEdits = "Messages.SaveEditHistory"
    case showArchivedEdits = "Messages.ShowEditHistory"
    case portableReply = "Messages.DeletedPortableReplies"

    case localPremium = "LocalPremium.Enabled"
    case savedTags = "LocalPremium.SavedTags"
    case enhancedTranslation = "EnhancedTranslation"
    case onDeviceTranslation = "Translation.OnDeviceOnly"
    case movableAllChats = "UnlockDefaultChatFolder"
    case mediaGlass = "Glass.Enabled"

    static let productSettings: [Self] = [.localPremium, .savedTags, .enhancedTranslation, .onDeviceTranslation, .movableAllChats]

    var defaultValue: Bool {
        switch self {
        case .mediaGlass, .savedTags, .enhancedTranslation, .blockedMessages, .blockedReactions, .archiveDeleted, .showArchivedDeleted, .archiveEdits, .showArchivedEdits, .portableReply:
            return true
        default:
            return false
        }
    }
}

public struct JerkgramPrivacySettings: Codable, Equatable {
    private var overrides: [String: Bool] = [:]
    private var storedDownloadBoost: JerkgramDownloadBoostMode?

    public var downloadBoost: JerkgramDownloadBoostMode {
        get { self.storedDownloadBoost ?? .off }
        set { self.storedDownloadBoost = newValue == .off ? nil : newValue }
    }

    public init() {}

    public subscript(setting: JerkgramPrivacySetting) -> Bool {
        get { return self.overrides[setting.rawValue] ?? setting.defaultValue }
        set { self.overrides[setting.rawValue] = newValue == setting.defaultValue ? nil : newValue }
    }

    func suppressReadReceipt(isSecret: Bool) -> Bool {
        return !isSecret && self[.readMessages]
    }

    var usesArchive: Bool {
        return self[.archiveDeleted] || self[.archiveEdits] || self[.showArchivedDeleted] || self[.showArchivedEdits] || self[.portableReply]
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
        settings.importLegacy(peerId: peerId, isTesting: isTesting, settings: JerkgramPrivacySetting.allCases, readLegacy: readLegacy)
        return settings
    }

    mutating func importLegacyArchive(peerId: Int64, isTesting: Bool, readLegacy: (String) -> Bool?) {
        self.importLegacy(peerId: peerId, isTesting: isTesting,
            settings: [.archiveDeleted, .showArchivedDeleted, .archiveEdits, .showArchivedEdits, .portableReply], readLegacy: readLegacy)
    }

    mutating func importLegacyProductSettings(peerId: Int64, isTesting: Bool, readLegacy: (String) -> Bool?) {
        self.importLegacy(peerId: peerId, isTesting: isTesting, settings: JerkgramPrivacySetting.productSettings, readLegacy: readLegacy)
    }

    private mutating func importLegacy(peerId: Int64, isTesting: Bool, settings: [JerkgramPrivacySetting], readLegacy: (String) -> Bool?) {
        guard !isTesting else { return }
        for setting in settings {
            let key = "jerkgram.account.\(peerId).setting.jerkgram.\(setting.rawValue)"
            if let value = readLegacy(key) {
                self[setting] = value
            }
        }
    }
}

struct JerkgramPrivacyLifetime {
    private(set) var snapshot: JerkgramPrivacySettings?
    private(set) var revision: UInt64 = 0
    private(set) var savedTagsRevision: UInt64 = 0
    private(set) var folderRevision: UInt64 = 0

    init(settings: JerkgramPrivacySettings) {
        self.snapshot = settings
    }

    mutating func update(_ settings: JerkgramPrivacySettings) -> Bool {
        guard let snapshot = self.snapshot, snapshot != settings else { return false }
        if (snapshot[.localPremium] && snapshot[.savedTags]) != (settings[.localPremium] && settings[.savedTags]) {
            self.savedTagsRevision &+= 1
        }
        if snapshot[.movableAllChats] != settings[.movableAllChats] {
            self.folderRevision &+= 1
        }
        self.snapshot = settings
        self.revision &+= 1
        return true
    }

    mutating func close() {
        self.snapshot = nil
        self.revision &+= 1
        self.savedTagsRevision &+= 1
        self.folderRevision &+= 1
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
