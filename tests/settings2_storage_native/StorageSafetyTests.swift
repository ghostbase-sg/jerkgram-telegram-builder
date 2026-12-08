import Foundation

private enum FixtureFailure: Error { case replace }
private final class Store: JerkgramEventStore {
    var values: [JerkgramCanonicalEvent] = []
    var fail = false
    var replacements = 0
    func append(_ event: JerkgramCanonicalEvent) throws { values.append(event) }
    func events(accountPeerId: Int64, chatPeerId: Int64?) throws -> [JerkgramCanonicalEvent] { values }
    func replaceAtomically(accountPeerId: Int64, events: [JerkgramCanonicalEvent]) throws {
        replacements += 1
        if fail { throw FixtureFailure.replace }
        values = events
    }
}
private func require(_ value: Bool, _ message: String) { precondition(value, message) }
private func rejected(_ body: () throws -> Void) { do { try body(); fatalError("expected rejection") } catch {} }
private func event(_ id: String, account: Int64 = 1, path: String? = "shared.bin") -> JerkgramCanonicalEvent {
    JerkgramCanonicalEvent(accountPeerId: account, chatPeerId: 2, eventId: JerkgramEventId(rawValue: id), sequence: 1, kind: .recoveredMedia, senderPeerId: nil, messageNamespace: nil, messageId: nil, observedAtMs: 1, payload: JerkgramEventPayload(mediaRelativePath: path, mediaByteCount: 4))
}
@main struct StorageSafetyTests {
    static func main() throws {
        let valid = JerkgramArchiveManifestV2(createdAtMs: 0, accounts: [])
        let encoded = try JSONEncoder().encode(valid)
        var object = try JSONSerialization.jsonObject(with: encoded) as! [String: Any]
        object["schemaVersion"] = 999
        let invalid = try JSONDecoder().decode(JerkgramArchiveManifestV2.self, from: JSONSerialization.data(withJSONObject: object))
        rejected { try JerkgramArchiveV2.validateManifestVersion(invalid) }
        try JerkgramArchiveV2.validateManifestVersion(valid)
        let settings = JerkgramSettingsSnapshot(accountPeerId: 1)
        let retention = JerkgramRetentionConfiguration(accountPeerId: 1)
        try JerkgramArchiveV2.validateAccountPayloads(accountPeerId: 1, settings: settings, retention: retention, events: [event("a")])
        rejected { try JerkgramArchiveV2.validateAccountPayloads(accountPeerId: 1, settings: settings, retention: JerkgramRetentionConfiguration(accountPeerId: 99), events: []) }
        rejected { try JerkgramArchiveV2.validateAccountPayloads(accountPeerId: 1, settings: JerkgramSettingsSnapshot(accountPeerId: 99), retention: retention, events: []) }
        rejected { try JerkgramArchiveV2.validateAccountPayloads(accountPeerId: 1, settings: settings, retention: retention, events: [event("foreign", account: 99)]) }
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let file = root.appendingPathComponent("shared.bin")
        try Data([1,2,3,4]).write(to: file)
        let store = Store()
        let a = event("a")
        let expired = JerkgramRetentionEngine.cleanupPlan(events: [a], policy: JerkgramRetentionPolicy(historyDuration: .days7, mediaByteLimit: .unlimited), nowMs: 8 * 86_400_000)
        store.fail = true
        rejected { try JerkgramRetentionEngine.applyCleanup(accountPeerId: 1, originalEvents: [a], plan: expired, mediaRootURL: root, eventStore: store) }
        require(FileManager.default.fileExists(atPath: file.path), "failed replacement destroyed media")
        store.fail = false
        let shared = JerkgramCleanupPlan(retainedEvents: [event("b")], expiredEventIds: [a.eventId], mediaEventIdsToRemove: [], mediaBytesToRemove: 0)
        try JerkgramRetentionEngine.applyCleanup(accountPeerId: 1, originalEvents: [a, event("b")], plan: shared, mediaRootURL: root, eventStore: store)
        require(FileManager.default.fileExists(atPath: file.path), "deleted media still referenced by retained event")
        let calls = store.replacements
        rejected { try JerkgramRetentionEngine.applyCleanup(accountPeerId: 1, originalEvents: [event("foreign", account: 99)], plan: expired, mediaRootURL: root, eventStore: store) }
        let foreignPlan = JerkgramCleanupPlan(retainedEvents: [event("foreign", account: 99)], expiredEventIds: [], mediaEventIdsToRemove: [], mediaBytesToRemove: 0)
        rejected { try JerkgramRetentionEngine.applyCleanup(accountPeerId: 1, originalEvents: [a], plan: foreignPlan, mediaRootURL: root, eventStore: store) }
        require(store.replacements == calls, "cross-account input reached store mutation")
        try JerkgramRetentionEngine.applyCleanup(accountPeerId: 1, originalEvents: [a], plan: expired, mediaRootURL: root, eventStore: store)
        require(!FileManager.default.fileExists(atPath: file.path), "committed expiry did not delete unreferenced media")
        print("PASS storage safety native regressions")
    }
}
