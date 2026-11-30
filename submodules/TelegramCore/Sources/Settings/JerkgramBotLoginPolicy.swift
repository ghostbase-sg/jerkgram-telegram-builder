import Foundation

enum JerkgramBotLoginPolicy {
    static func parse(_ rawValue: String) -> (peerId: Int64, token: String)? {
        let token = rawValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard token.utf8.count <= 256, let separator = token.firstIndex(of: ":") else { return nil }
        let prefix = token[..<separator]
        let secret = token[token.index(after: separator)...]
        guard !prefix.isEmpty, prefix.utf8.allSatisfy({ (48 ... 57).contains($0) }),
              let id = Int64(prefix), (1 ... 0x7fff_ffff_ff).contains(id),
              !secret.isEmpty, secret.utf8.allSatisfy({ (48 ... 57).contains($0) || (65 ... 90).contains($0) || (97 ... 122).contains($0) || $0 == 45 || $0 == 95 }) else { return nil }
        return (id, token)
    }

    static func migrationDatacenter(_ description: String) -> Int32? {
        for prefix in ["PHONE_MIGRATE_", "USER_MIGRATE_", "NETWORK_MIGRATE_"] where description.hasPrefix(prefix) {
            guard let dc = Int32(description.dropFirst(prefix.count)), dc > 0 else { return nil }
            return dc
        }
        return nil
    }
}
