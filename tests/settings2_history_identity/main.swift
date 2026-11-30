import Foundation

// Minimal type facades exercise the unchanged pure classification function.
// This does not execute Postbox, RPC or actual Telegram peer decoding.
struct PeerId {
    let value: Int64
    func toInt64() -> Int64 { self.value }
}
protocol Peer {}
final class TelegramUser: Peer {
    let botInfo: Int?
    init(bot: Bool) { self.botInfo = bot ? 1 : nil }
}
final class OtherPeer: Peer {}
// PRODUCTION_CLASSIFICATION
let account = PeerId(value: 91234567890123)
let key = "jerkgram.BotAccount.\(account.toInt64())"
let previous = UserDefaults.standard.object(forKey: key)
defer {
    if let previous { UserDefaults.standard.set(previous, forKey: key) }
    else { UserDefaults.standard.removeObject(forKey: key) }
}
for marker in [false, true] {
    UserDefaults.standard.set(marker, forKey: key)
    precondition(!jerkgramIsBotAccount(accountPeerId: account, peer: TelegramUser(bot: false)))
    precondition(jerkgramIsBotAccount(accountPeerId: account, peer: TelegramUser(bot: true)))
    precondition(jerkgramIsBotAccount(accountPeerId: account, peer: nil) == marker)
    precondition(jerkgramIsBotAccount(accountPeerId: account, peer: OtherPeer()) == marker)
}
print("PASS actual classification body: self botInfo overrides stale marker; missing peer fallback; Postbox/network separate")
