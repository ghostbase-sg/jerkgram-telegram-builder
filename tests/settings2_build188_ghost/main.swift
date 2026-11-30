import Foundation

// Deterministically exercise the synchronous notification timing permitted by
// the187 owner. Actual iOS notification delivery is a separate device check.
final class SynchronousNotificationDefaults: UserDefaults {
    override func set(_ value: Any?, forKey key: String) {
        super.set(value, forKey: key)
        NotificationCenter.default.post(name: UserDefaults.didChangeNotification, object: self)
    }
}
precondition(Thread.isMainThread)
var inline = false
Queue.mainQueue().async { inline = true }
precondition(inline, "Actual SSignalKit mainQueue.async is immediate on main")
let suite = "settings2.188.reentry.\(UUID().uuidString)"
let defaults = SynchronousNotificationDefaults(suiteName: suite)!
let policy = JerkgramGhostModePolicy(defaults: defaults)
var observer: NSObjectProtocol?
if CommandLine.arguments.contains("--old-route") {
    observer = NotificationCenter.default.addObserver(forName: UserDefaults.didChangeNotification, object: defaults, queue: .main) { _ in
        Queue.mainQueue().async { policy.reload(accountPeerId: 111) }
    }
}
policy.update(accountPeerId: 111, peerOverrides: [777: [.readMessages: .suppress]])
precondition(policy.peerOverrides(accountPeerId: 111)[777]?[.readMessages] == .suppress)
if let observer { NotificationCenter.default.removeObserver(observer) }
defaults.removePersistentDomain(forName: suite)
print("PASS recovered route writes and reads actual production policy without reentrant observer")
