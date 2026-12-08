import Foundation

func expect(_ value: @autoclosure () -> Bool, _ message: String) {
    if !value() { fatalError(message) }
}

let suite = "settings2.ghost.fixture.\(UUID().uuidString)"
let defaults = UserDefaults(suiteName: suite)!
defer { defaults.removePersistentDomain(forName: suite) }
let policy = JerkgramGhostModePolicy(defaults: defaults, cacheLimit: 4)
let a: Int64 = 111
let b: Int64 = 222
let c: Int64 = 333
let peer: Int64 = -1000012345678

// A projected legacy global must never leak into fresh accounts B or C.
defaults.set(true, forKey: "jerkgram.GhostMode.ReadMessages")
defaults.set(true, forKey: "jerkgram.account.111.setting.jerkgram.GhostMode.ReadMessages")
policy.reload(accountPeerId: a)
policy.reload(accountPeerId: b)
policy.reload(accountPeerId: c)
expect(policy.masterEnabled(accountPeerId: a), "absent master preserves prior child behavior")
expect(policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .readMessages), "A scoped child retained")
expect(!policy.shouldSuppress(accountPeerId: b, peerId: peer, flag: .readMessages), "B isolated")
expect(!policy.shouldSuppress(accountPeerId: c, peerId: peer, flag: .readMessages), "C isolated")
for flag in JerkgramGhostFlag.allCases {
    expect(!policy.configuredValue(accountPeerId: b, flag: flag), "old child default false")
}

policy.update(accountPeerId: a, masterEnabled: false)
expect(!policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .readMessages), "master off")
expect(policy.configuredValue(accountPeerId: a, flag: .readMessages), "master preserves child")
policy.update(accountPeerId: a, masterEnabled: true,
    flags: [.typingActions: true, .presence: true, .scheduledSend: true],
    peerOverrides: [peer: [.readMessages: .allow, .typingActions: .inherit,
        .recordingActions: .suppress, .presence: .allow, .scheduledSend: .allow]])
expect(!policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .readMessages), "peer allow wins")
expect(policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .typingActions), "inherit global child")
expect(policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .recordingActions), "peer suppress wins")
expect(policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .presence), "presence ignores peers")
expect(policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .scheduledSend), "schedule ignores peers")
expect(policy.peerOverrides(accountPeerId: a)[peer]?[.presence] == nil, "no presence exceptions stored")
expect(policy.shouldSuppress(accountPeerId: a, peerId: peer + 1, flag: .readMessages), "exact peer identity")
expect(!policy.shouldSuppress(accountPeerId: b, peerId: peer, flag: .recordingActions), "exception account isolation")
policy.update(accountPeerId: a, masterEnabled: false)
expect(!policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .recordingActions), "master defeats exception")
policy.update(accountPeerId: a, masterEnabled: true)
policy.reload(accountPeerId: a)
expect(!policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .readMessages), "exceptions persist")
policy.removePeerOverride(accountPeerId: a, peerId: peer)
expect(policy.shouldSuppress(accountPeerId: a, peerId: peer, flag: .readMessages), "remove restores inherit")
expect(policy.peerOverrides(accountPeerId: a).isEmpty, "remove updates snapshot")
let scopedChildren: [(JerkgramGhostFlag, String)] = [
    (.readMessages, "jerkgram.GhostMode.ReadMessages"),
    (.typingActions, "jerkgram.GhostMode.TypingActions"),
    (.recordingActions, "jerkgram.GhostMode.HideRecording"),
    (.uploadingActions, "jerkgram.GhostMode.HideUploading"),
    (.stickerActivity, "jerkgram.GhostMode.HideStickerActivity"),
    (.gameActivity, "jerkgram.GhostMode.HideGameActivity"),
    (.emojiActivity, "jerkgram.GhostMode.HideEmojiActivity"),
    (.presence, "jerkgram.GhostMode.Presence"),
    (.scheduledSend, "jerkgram.GhostMode.ScheduledSend")
]
for (flag, literal) in scopedChildren {
    defaults.set(true, forKey: "jerkgram.account.333.setting.\(literal)")
    policy.reload(accountPeerId: c)
    expect(policy.shouldSuppress(accountPeerId: c, flag: flag), "existing child key must be honored")
}
let perPeer: [JerkgramGhostFlag] = [.readMessages, .typingActions, .recordingActions,
    .uploadingActions, .stickerActivity, .gameActivity, .emojiActivity]
for flag in perPeer {
    policy.update(accountPeerId: c, peerOverrides: [peer: [flag: .allow]])
    expect(!policy.shouldSuppress(accountPeerId: c, peerId: peer, flag: flag), "all seven exceptions work")
    policy.update(accountPeerId: c, peerOverrides: [peer: [flag: .inherit]])
    expect(policy.shouldSuppress(accountPeerId: c, peerId: peer, flag: flag), "all seven inherit")
}
expect(policy.peerOverrides(accountPeerId: c).isEmpty, "all inherits remove peer")

// External storage changes are invisible until explicit reload.
defaults.set(false, forKey: "jerkgram.account.111.setting.jerkgram.GhostMode.ReadMessages")
expect(policy.shouldSuppress(accountPeerId: a, flag: .readMessages), "hot path uses cache")
policy.reload(accountPeerId: a)
expect(!policy.shouldSuppress(accountPeerId: a, flag: .readMessages), "reload sees change")

// Malformed master/children/exception payload cannot accidentally enable suppression.
defaults.set("yes", forKey: "jerkgram.account.111.setting.jerkgram.GhostMode.Enabled")
policy.reload(accountPeerId: a)
expect(!policy.shouldSuppress(accountPeerId: a, flag: .typingActions), "corrupt master fails closed")
defaults.set(true, forKey: "jerkgram.account.111.setting.jerkgram.GhostMode.Enabled")
defaults.set("bad", forKey: "jerkgram.account.111.setting.jerkgram.GhostMode.Exceptions")
policy.reload(accountPeerId: a)
expect(!policy.shouldSuppress(accountPeerId: a, flag: .typingActions), "corrupt config fails closed")
defaults.removeObject(forKey: "jerkgram.account.111.setting.jerkgram.GhostMode.Exceptions")
defaults.set("true", forKey: "jerkgram.account.111.setting.jerkgram.GhostMode.TypingActions")
policy.reload(accountPeerId: a)
expect(!policy.shouldSuppress(accountPeerId: a, flag: .typingActions), "corrupt child fails closed")
policy.update(accountPeerId: a, flags: [.typingActions: true])
expect(policy.shouldSuppress(accountPeerId: a, flag: .typingActions), "settings repairs child and cache")

// Serialized batches for one account cannot lose independent updates.
DispatchQueue.concurrentPerform(iterations: 7) { index in
    policy.update(accountPeerId: b, peerOverrides: [Int64(index): [.readMessages: .suppress]])
}
policy.reload(accountPeerId: b)
expect(policy.peerOverrides(accountPeerId: b).count == 7, "concurrent batches retain all peers")
policy.reload(accountPeerId: a)
for account in [Int64(444), 555, 666, 777] { policy.reload(accountPeerId: account) }
expect(!policy.shouldSuppress(accountPeerId: a, flag: .typingActions), "evicted account fails closed without IO")
policy.reload(accountPeerId: a)
expect(policy.shouldSuppress(accountPeerId: a, flag: .typingActions), "evicted account reload restores persisted config")
// Every live Account owns a registration. More than eight live contexts must
// never lose their policy merely because another account runs in background.
var registrations: [JerkgramGhostModePolicy.Registration] = []
for account in Int64(1000) ..< 1012 {
    policy.update(accountPeerId: account, flags: [.readMessages: true])
    registrations.append(policy.retain(accountPeerId: account))
}
for account in Int64(1000) ..< 1012 {
    expect(policy.shouldSuppress(accountPeerId: account, flag: .readMessages), "live account survives LRU pressure")
}
let duplicate = policy.retain(accountPeerId: 1000)
registrations.removeAll()
expect(policy.shouldSuppress(accountPeerId: 1000, flag: .readMessages), "duplicate account registration pins until last release")
withExtendedLifetime(duplicate) {}
// A separate configured account distinguishes cached policy from a live,
// valid registration. Malformed settings remain visible but not effective.
let readinessAccount: Int64 = 987
policy.reload(accountPeerId: readinessAccount)
expect(!policy.isReady(accountPeerId: readinessAccount), "cache alone is not readiness")
var readinessRegistration: JerkgramGhostModePolicy.Registration? = policy.retain(accountPeerId: readinessAccount)
expect(readinessRegistration != nil && policy.isReady(accountPeerId: readinessAccount), "live valid account ready")
defaults.set("invalid", forKey: "jerkgram.account.987.setting.jerkgram.GhostMode.ReadMessages")
policy.reload(accountPeerId: readinessAccount)
expect(!policy.isReady(accountPeerId: readinessAccount), "invalid config explicitly not ready")
expect(!policy.shouldSuppress(accountPeerId: readinessAccount, flag: .readMessages), "existing behavior unchanged for invalid config")
defaults.set(true, forKey: "jerkgram.account.987.setting.jerkgram.GhostMode.ReadMessages")
policy.reload(accountPeerId: readinessAccount)
expect(policy.isReady(accountPeerId: readinessAccount), "valid repaired policy ready")
readinessRegistration = nil
expect(!policy.isReady(accountPeerId: readinessAccount), "released account not ready")
print("PASS: Settings2 ghost production policy: isolation, master, tri-state, global flags, corruption, cache, concurrency")
