import Foundation

private final class SettingsGate: JerkgramSettingsSnapshotStore {
    let reading = DispatchSemaphore(value: 0)
    let appendAttempt = DispatchSemaphore(value: 0)
    let appendFinished = DispatchSemaphore(value: 0)
    var snapshotCalls = 0
    func snapshot(accountPeerId: Int64) throws -> JerkgramSettingsSnapshot {
        snapshotCalls += 1
        if snapshotCalls == 1 {
            reading.signal()
            precondition(appendAttempt.wait(timeout: .now() + 5) == .success)
            // Import already read canonical events. The concurrent writer must
            // remain blocked until the complete import transaction commits.
            precondition(appendFinished.wait(timeout: .now() + .milliseconds(100)) == .timedOut, "append entered import's read/replace window")
        }
        return JerkgramSettingsSnapshot(accountPeerId: accountPeerId)
    }
    func replace(_ snapshot: JerkgramSettingsSnapshot) throws {}
}
private func event(_ id: String, sequence: Int64) -> JerkgramCanonicalEvent {
    JerkgramCanonicalEvent(accountPeerId: 1, chatPeerId: 2, eventId: JerkgramEventId(rawValue: id), sequence: sequence, kind: .deletedMessage, senderPeerId: nil, messageNamespace: nil, messageId: nil, observedAtMs: sequence, payload: JerkgramEventPayload(text: id))
}
@main struct StoreTransactionTests {
    static func main() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let store = JerkgramJSONLEventStore(rootURL: root)
        let anotherInstance = JerkgramJSONLEventStore(rootURL: root)
        try store.append(event("original", sequence: 1))
        let gate = SettingsGate()
        let finished = DispatchSemaphore(value: 0)
        DispatchQueue.global().async {
            precondition(gate.reading.wait(timeout: .now() + 5) == .success)
            gate.appendAttempt.signal()
            do { try anotherInstance.append(event("concurrent", sequence: 3)) }
            catch { fatalError("concurrent append failed: \(error)") }
            gate.appendFinished.signal()
            finished.signal()
        }
        try JerkgramArchiveTransaction.apply(
            selectedAccountPeerIds: [1], availableAccountPeerIds: [1],
            incomingEvents: [1: [event("imported", sequence: 2)]],
            incomingSettings: [1: JerkgramSettingsSnapshot(accountPeerId: 1)], confirmSettingsChanges: true,
            eventStore: store, settingsStore: gate
        )
        precondition(finished.wait(timeout: .now() + 5) == .success, "append did not resume after commit")
        let ids = Set(try store.events(accountPeerId: 1, chatPeerId: nil).map { $0.eventId.rawValue })
        precondition(ids == ["original", "imported", "concurrent"], "import overwrote concurrent capture")
        // The cleanup caller uses the same guard and nested store methods.
        try store.withExclusiveAccess {
            let snapshot = try store.events(accountPeerId: 1, chatPeerId: nil)
            try store.replaceAtomically(accountPeerId: 1, events: snapshot)
        }
        print("PASS real JSONL import transaction serializes concurrent append across store instances")
    }
}
