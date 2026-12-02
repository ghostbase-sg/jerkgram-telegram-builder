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

    init(owner: Int64, peer: Int64, testing: Bool) {
        self.schema = 1
        self.owner = owner
        self.peer = peer
        self.testing = testing
    }

    func belongsTo(owner: Int64, peer: Int64, testing: Bool) -> Bool {
        return self.schema == 1 && self.owner == owner && self.peer == peer && self.testing == testing
            && self.revision >= 0
            && (self.emojiFileId.map { $0 > 0 } ?? true)
            && (self.replyEmoji.map { $0 > 0 } ?? true)
            && (self.profileEmoji.map { $0 > 0 } ?? true)
            && (self.emojiExpiration.map { $0 >= 0 } ?? true)
            && (self.nameColor.map { $0 >= 0 } ?? true)
            && (self.profileColor.map { $0 >= 0 } ?? true)
    }

    func updatingColors(nameColor: Int32?, profileColor: Int32?, replyEmoji: Int64?, profileEmoji: Int64?) -> Self? {
        guard self.revision < Int64.max else { return nil }
        var result = self
        result.colorsEnabled = true
        result.nameColor = nameColor
        result.profileColor = profileColor
        result.replyEmoji = replyEmoji
        result.profileEmoji = profileEmoji
        guard result.belongsTo(owner: self.owner, peer: self.peer, testing: self.testing) else { return nil }
        if result != self {
            result.revision += 1
        }
        return result
    }
}
