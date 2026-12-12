import Foundation

/// Adapts ordinary link input to Telegram's existing local contact route.
/// The stock resolver alone determines whether a peer exists and is available.
enum JerkgramContactReference {
    static func mentionURL(_ mention: String) -> String? {
        var value = mention.trimmingCharacters(in: .whitespacesAndNewlines)[...]
        if value.first == "@" {
            value = value.dropFirst()
        }
        if value.prefix(2).lowercased() == "id" {
            value = value.dropFirst(2)
        }
        guard !value.isEmpty, value.utf8.allSatisfy({ (48 ... 57).contains($0) }),
              let path = self.path(Int64(value)) else {
            return nil
        }
        return "https://t.me" + path
    }

    static func openMessagePath(userId: String?) -> String? {
        // Preserve the native query parser's decoding and integer conventions.
        return self.path(userId.flatMap { Int64($0) })
    }

    private static func path(_ value: Int64?) -> String? {
        // Postbox Peer.Id(rawValue:) accepts only 56 bits for positive IDs.
        guard let value, value > 0, value <= 0x00ff_ffff_ffff_ffff else {
            return nil
        }
        return "/@id\(value)"
    }
}
