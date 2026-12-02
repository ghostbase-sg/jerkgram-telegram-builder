public enum JerkgramAppearanceEdit<Value> {
    case unchanged
    case inherit
    case set(Value?)
}

public struct JerkgramLocalEmojiStatus: Equatable {
    public let fileId: Int64
    public let expirationDate: Int32?

    public init(fileId: Int64, expirationDate: Int32?) {
        self.fileId = fileId
        self.expirationDate = expirationDate
    }

    public func isActive(at timestamp: Double) -> Bool {
        return self.expirationDate.map { timestamp < Double($0) } ?? true
    }
}

/// Stable Build 183 wire fields under the existing account preference key.
public struct JerkgramLocalAppearanceSettings: Codable, Equatable {
    public let schema: Int32
    public let owner: Int64
    public let peer: Int64
    public let testing: Bool
    public internal(set) var revision: Int64 = 0
    public internal(set) var enabled = false
    public internal(set) var emojiEnabled = false
    public internal(set) var emojiFileId: Int64?
    public internal(set) var emojiExpiration: Int32?
    public internal(set) var colorsEnabled = false
    public internal(set) var nameColor: Int32?
    public internal(set) var profileColor: Int32?
    public internal(set) var replyEmoji: Int64?
    public internal(set) var profileEmoji: Int64?
    // nil denotes Build 183 and first-slice records. A set bit with no value means clear.
    var colorOverrides: Int32?

    init(owner: Int64, peer: Int64, testing: Bool) {
        self.schema = 1
        self.owner = owner
        self.peer = peer
        self.testing = testing
        self.colorOverrides = 0
    }

    func belongsTo(owner: Int64, peer: Int64, testing: Bool) -> Bool {
        return self.schema == 1 && self.owner == owner && self.peer == peer && self.testing == testing
            && self.revision >= 0
            && (self.colorOverrides.map { $0 & ~15 == 0 } ?? true)
            && (self.emojiFileId.map { $0 > 0 } ?? true)
            && (self.replyEmoji.map { $0 > 0 } ?? true)
            && (self.profileEmoji.map { $0 > 0 } ?? true)
            && (self.emojiExpiration.map { $0 >= 0 } ?? true)
            && (self.nameColor.map { $0 >= 0 } ?? true)
            && (self.profileColor.map { $0 >= 0 } ?? true)
    }

    enum ColorField: Int32 {
        case name = 1
        case profile = 2
        case replyEmoji = 4
        case profileEmoji = 8
    }

    private var effectiveColorOverrides: Int32 {
        return self.colorOverrides ?? (self.nameColor == nil ? 14 : 15)
    }

    func overrides(_ field: ColorField) -> Bool {
        return self.effectiveColorOverrides & field.rawValue != 0
    }

    public var localEmojiStatus: JerkgramLocalEmojiStatus? {
        guard self.emojiEnabled, let fileId = self.emojiFileId else { return nil }
        return JerkgramLocalEmojiStatus(fileId: fileId, expirationDate: self.emojiExpiration)
    }

    func updating(colorsEnabled: Bool? = nil, nameColor: JerkgramAppearanceEdit<Int32> = .unchanged,
                  profileColor: JerkgramAppearanceEdit<Int32> = .unchanged, replyEmoji: JerkgramAppearanceEdit<Int64> = .unchanged,
                  profileEmoji: JerkgramAppearanceEdit<Int64> = .unchanged,
                  emojiStatus: JerkgramAppearanceEdit<JerkgramLocalEmojiStatus> = .unchanged) -> Self? {
        var result = self
        var mask = self.effectiveColorOverrides
        func apply<Value>(_ edit: JerkgramAppearanceEdit<Value>, field: ColorField, value: inout Value?) {
            switch edit {
            case .unchanged:
                break
            case .inherit:
                mask &= ~field.rawValue
                value = nil
            case let .set(newValue):
                mask |= field.rawValue
                value = newValue
            }
        }
        apply(nameColor, field: .name, value: &result.nameColor)
        apply(profileColor, field: .profile, value: &result.profileColor)
        apply(replyEmoji, field: .replyEmoji, value: &result.replyEmoji)
        apply(profileEmoji, field: .profileEmoji, value: &result.profileEmoji)
        if mask != self.effectiveColorOverrides {
            result.colorOverrides = mask
        }
        if let colorsEnabled {
            result.colorsEnabled = colorsEnabled
        }
        switch emojiStatus {
        case .unchanged:
            break
        case .inherit, .set(nil):
            // Fall back to the server status and keep the last local selection.
            result.emojiEnabled = false
        case let .set(status?):
            result.emojiEnabled = true
            result.emojiFileId = status.fileId
            result.emojiExpiration = status.expirationDate
        }
        guard result.belongsTo(owner: self.owner, peer: self.peer, testing: self.testing) else { return nil }
        if result != self {
            guard self.revision < Int64.max else { return nil }
            result.revision += 1
        }
        return result
    }
}
