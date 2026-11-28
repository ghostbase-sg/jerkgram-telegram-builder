import Foundation

@main struct NativeMediaRetentionTests {
    static func main() throws {
        let suite = "settings2-media-" + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        let a: Int64 = 910001, b: Int64 = 910002
        defaults.set(a, forKey: "jerkgram.Settings.ActiveProjectionAccount.V176")
        defaults.set(11, forKey: "jerkgram.Messages.DeletedMediaRetentionDays")
        defaults.set(1234567, forKey: "jerkgram.Messages.DeletedMediaCacheLimit")
        let legacy = JerkgramRetentionRuntime.nativeMediaAccountPolicy(accountPeerId: a, userDefaults: defaults)
        precondition(legacy.historyDurationMs == 11 * 86_400_000 && legacy.mediaByteLimit == 1234567)
        let other = JerkgramRetentionRuntime.nativeMediaAccountPolicy(accountPeerId: b, userDefaults: defaults)
        precondition(other.historyDurationMs == 30 * 86_400_000 && other.mediaByteLimit == 1_073_741_824)
        var config = JerkgramRetentionRuntime.configuration(accountPeerId: a, userDefaults: defaults)
        config.accountPolicy.archiveSecretChats = true
        try JerkgramRetentionRuntime.save(config, userDefaults: defaults)
        precondition(JerkgramRetentionRuntime.nativeMediaAccountPolicy(accountPeerId: a, userDefaults: defaults) == legacy, "unrelated flag erased exact legacy limits")
        config.accountPolicy.historyDuration = .forever
        config.accountPolicy.mediaByteLimit = .unlimited
        try JerkgramRetentionRuntime.save(config, userDefaults: defaults)
        let explicit = JerkgramRetentionRuntime.nativeMediaAccountPolicy(accountPeerId: a, userDefaults: defaults)
        precondition(explicit.historyDurationMs == nil && explicit.mediaByteLimit == nil)
        let c: Int64 = 910003
        defaults.set(c, forKey: "jerkgram.Settings.ActiveProjectionAccount.V176")
        let stored = JerkgramRetentionConfiguration(accountPeerId: c, accountPolicy: JerkgramRetentionPolicy(historyDuration: .forever, mediaByteLimit: .unlimited))
        defaults.set(try JSONEncoder().encode(stored), forKey: "jerkgram.retention.account.\(c)")
        precondition(JerkgramRetentionRuntime.nativeMediaAccountPolicy(accountPeerId: c, userDefaults: defaults) == explicit, "stored Forever/Unlimited lost")
        let files = [
            JerkgramNativeMediaFile(relativePath: "1_0_1/a", chatPeerId: 1, bytes: 9, modifiedAtMs: 0),
            JerkgramNativeMediaFile(relativePath: "2_0_1/b", chatPeerId: 2, bytes: 9, modifiedAtMs: 0)
        ]
        var policy = JerkgramRetentionConfiguration(accountPeerId: a, accountPolicy: JerkgramRetentionPolicy(historyDuration: .days7, mediaByteLimit: .disabled), chatOverrides: [JerkgramChatRetentionOverride(chatPeerId: 1, historyDuration: .forever, mediaByteLimit: .unlimited)])
        let removed = JerkgramNativeMediaRetentionEngine.cleanupPaths(files: files, configuration: policy, accountPolicy: JerkgramNativeMediaRetentionPolicy(policy: policy.accountPolicy), nowMs: 40 * 86_400_000)
        precondition(!removed.contains(files[0].relativePath) && removed.contains(files[1].relativePath))
        policy.accountPolicy.historyDuration = .forever
        policy.accountPolicy.mediaByteLimit = .unlimited
        policy.chatOverrides = [JerkgramChatRetentionOverride(chatPeerId: 2, historyDuration: .days7)]
        precondition(JerkgramNativeMediaRetentionEngine.cleanupPaths(files: files, configuration: policy, accountPolicy: JerkgramNativeMediaRetentionPolicy(policy: policy.accountPolicy), nowMs: 40 * 86_400_000) == [files[1].relativePath])
        policy.chatOverrides = [JerkgramChatRetentionOverride(chatPeerId: 2, mediaByteLimit: .disabled)]
        precondition(JerkgramNativeMediaRetentionEngine.cleanupPaths(files: files, configuration: policy, accountPolicy: JerkgramNativeMediaRetentionPolicy(policy: policy.accountPolicy), nowMs: 0) == [files[1].relativePath])
        let negativeSuite = "settings2-media-negative-" + UUID().uuidString
        let negative = UserDefaults(suiteName: negativeSuite)!
        defer { negative.removePersistentDomain(forName: negativeSuite) }
        negative.set(-1, forKey: "jerkgram.Messages.DeletedMediaRetentionDays")
        negative.set(-1, forKey: "jerkgram.Messages.DeletedMediaCacheLimit")
        let unlimited = JerkgramRetentionRuntime.nativeMediaAccountPolicy(accountPeerId: 910004, userDefaults: negative)
        precondition(unlimited.historyDurationMs == nil && unlimited.mediaByteLimit == nil)
        precondition(JerkgramRetentionRuntime.nativeMediaAccountPolicy(accountPeerId: 910005, userDefaults: negative).historyDurationMs == 30 * 86_400_000)
        print("PASS native media retention policy and exact legacy ownership")
    }
}
