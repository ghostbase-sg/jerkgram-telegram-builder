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

public enum JerkgramAppearanceFieldMode: Equatable {
    case inherit
    case override
    case clear
}

public enum JerkgramLocalEmojiProjection: Equatable {
    case inherit
    case clear
    case status(JerkgramLocalEmojiStatus)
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
    var emojiCleared: Bool?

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

    public enum ColorField: Int32, CaseIterable {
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

    public func mode(for field: ColorField) -> JerkgramAppearanceFieldMode {
        guard self.overrides(field) else { return .inherit }
        let hasValue: Bool
        switch field {
        case .name: hasValue = self.nameColor != nil
        case .profile: hasValue = self.profileColor != nil
        case .replyEmoji: hasValue = self.replyEmoji != nil
        case .profileEmoji: hasValue = self.profileEmoji != nil
        }
        return hasValue ? .override : .clear
    }

    public var emojiProjection: JerkgramLocalEmojiProjection {
        guard self.emojiEnabled else { return .inherit }
        if self.emojiCleared == true { return .clear }
        guard let fileId = self.emojiFileId else { return .inherit }
        return .status(JerkgramLocalEmojiStatus(fileId: fileId, expirationDate: self.emojiExpiration))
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
        // Legacy inference can change when a field is cleared even if the intended mask is unchanged.
        if mask != result.effectiveColorOverrides {
            result.colorOverrides = mask
        }
        if let colorsEnabled {
            result.colorsEnabled = colorsEnabled
        }
        switch emojiStatus {
        case .unchanged:
            break
        case .inherit:
            // Fall back to the server status and keep the last local selection.
            result.emojiEnabled = false
            result.emojiCleared = nil
        case .set(nil):
            result.emojiEnabled = true
            result.emojiCleared = true
        case let .set(status?):
            result.emojiEnabled = true
            result.emojiCleared = nil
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
