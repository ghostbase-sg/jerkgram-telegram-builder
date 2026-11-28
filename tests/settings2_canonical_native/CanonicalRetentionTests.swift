import Foundation

private let day: Int64 = 86_400_000
private let mb: Int64 = 1_048_576
private func event(_ id: String, chat: Int64 = 2, age: Int64 = 0, bytes: Int64? = nil, account: Int64 = 1) -> JerkgramCanonicalEvent {
    JerkgramCanonicalEvent(accountPeerId: account, chatPeerId: chat, eventId: JerkgramEventId(rawValue: id), sequence: 1, kind: .recoveredMedia, senderPeerId: nil, messageNamespace: nil, messageId: nil, observedAtMs: 100 * day - age * day, payload: JerkgramEventPayload(mediaRelativePath: bytes == nil ? nil : id + ".bin", mediaByteCount: bytes))
}
private func ids(_ plan: JerkgramCleanupPlan) -> Set<String> { Set(plan.retainedEvents.map { $0.eventId.rawValue }) }
private final class Store: JerkgramEventStore {
    var mutations = 0
    func append(_ event: JerkgramCanonicalEvent) throws { mutations += 1 }
    func events(accountPeerId: Int64, chatPeerId: Int64?) throws -> [JerkgramCanonicalEvent] { [] }
    func replaceAtomically(accountPeerId: Int64, events: [JerkgramCanonicalEvent]) throws { mutations += 1 }
}
private func rejected(_ body: () throws -> Void) {
    do { try body(); fatalError("expected account rejection") } catch {}
}
@main struct CanonicalRetentionTests {
    static func main() throws {
        let now = 100 * day
        var configuration = JerkgramRetentionConfiguration(accountPeerId: 1, accountPolicy: JerkgramRetentionPolicy(historyDuration: .days30, mediaByteLimit: .disabled), chatOverrides: [JerkgramChatRetentionOverride(chatPeerId: 2, historyDuration: .forever)])
        let oldForever = event("forever", age: 90, bytes: 100)
        let oldDefault = event("default", chat: 3, age: 90)
        var plan = JerkgramRetentionEngine.cleanupPlan(events: [oldForever, oldDefault], configuration: configuration, nowMs: now)
        precondition(ids(plan) == ["forever"])
        precondition(plan.expiredEventIds == [oldDefault.eventId])
        precondition(plan.mediaEventIdsToRemove.isEmpty, "account budget overrode explicit Forever")

        configuration = JerkgramRetentionConfiguration(accountPeerId: 1, accountPolicy: JerkgramRetentionPolicy(historyDuration: .forever, mediaByteLimit: .unlimited), chatOverrides: [JerkgramChatRetentionOverride(chatPeerId: 2, historyDuration: .days7)])
        let oldText = event("old-text", age: 8)
        let boundary = event("boundary", age: 7)
        let inherited = event("inherited", chat: 3, age: 90)
        plan = JerkgramRetentionEngine.cleanupPlan(events: [oldText, boundary, inherited], configuration: configuration, nowMs: now)
        precondition(ids(plan) == ["boundary", "inherited"], "duration must expire text-only events and keep exact cutoff")
        precondition(plan.expiredEventIds == [oldText.eventId])
        precondition(plan.mediaBytesToRemove == 0)

        configuration.chatOverrides = [JerkgramChatRetentionOverride(chatPeerId: 2, mediaByteLimit: .megabytes250)]
        let oldest = event("oldest", age: 1, bytes: 200 * mb)
        let newest = event("newest", bytes: 200 * mb)
        let other = event("other", chat: 3, bytes: 900 * mb)
        plan = JerkgramRetentionEngine.cleanupPlan(events: [oldest, newest, other], configuration: configuration, nowMs: now)
        precondition(plan.mediaEventIdsToRemove == [oldest.eventId], "finite chat budget must apply under global Unlimited")
        precondition(plan.mediaBytesToRemove == 200 * mb)
        precondition(plan.retainedEvents.count == 3, "media eviction removed canonical history")

        configuration = JerkgramRetentionConfiguration(accountPeerId: 1, accountPolicy: JerkgramRetentionPolicy(historyDuration: .forever, mediaByteLimit: .megabytes250), chatOverrides: [JerkgramChatRetentionOverride(chatPeerId: 2, mediaByteLimit: .unlimited)])
        plan = JerkgramRetentionEngine.cleanupPlan(events: [oldest, newest, other], configuration: configuration, nowMs: now)
        precondition(Set(plan.mediaEventIdsToRemove) == [other.eventId], "account budget must preserve explicit Unlimited")
        configuration.accountPolicy.mediaByteLimit = .unlimited
        configuration.chatOverrides = []
        plan = JerkgramRetentionEngine.cleanupPlan(events: [oldest, newest, other], configuration: configuration, nowMs: now)
        precondition(plan.mediaEventIdsToRemove.isEmpty)

        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let store = Store()
        let foreign = event("foreign", account: 99)
        rejected { try JerkgramRetentionEngine.applyCleanup(accountPeerId: 1, originalEvents: [foreign], plan: plan, mediaRootURL: root, eventStore: store) }
        let foreignPlan = JerkgramRetentionEngine.cleanupPlan(events: [foreign], configuration: configuration, nowMs: now)
        rejected { try JerkgramRetentionEngine.applyCleanup(accountPeerId: 1, originalEvents: [], plan: foreignPlan, mediaRootURL: root, eventStore: store) }
        precondition(store.mutations == 0, "foreign account reached mutation")
        print("PASS canonical effective chat duration / per-chat and account budgets / Unlimited / account guard")
    }
}
