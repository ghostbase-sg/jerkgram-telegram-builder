import Foundation

@main struct ArchiveMergeTests {
    static func main() throws {
        let manager = FileManager.default
        let root = manager.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? manager.removeItem(at: root) }
        let store = JerkgramJSONLEventStore(rootURL: root)
        func event(_ id: String, sequence: Int64, text: String = "original", account: Int64 = 1) -> JerkgramCanonicalEvent {
            JerkgramCanonicalEvent(accountPeerId: account, chatPeerId: 2, eventId: JerkgramEventId(rawValue: id), sequence: sequence, kind: .deletedMessage, senderPeerId: nil, messageNamespace: 0, messageId: nil, observedAtMs: 123, payload: JerkgramEventPayload(text: text))
        }
        let original = event("old", sequence: 1)
        try store.append(original)
        let incoming = event("import", sequence: 2)
        try store.mergeArchiveEvents(accountPeerId: 1, events: [original, incoming])
        let live = event("live-after-interruption", sequence: 3)
        try store.append(live)
        try JerkgramJSONLEventStore(rootURL: root).mergeArchiveEvents(accountPeerId: 1, events: [original, incoming])
        let afterRetry = try store.events(accountPeerId: 1, chatPeerId: nil)
        precondition(afterRetry == [original, incoming, live], "retry must preserve new live captures and deduplicate import")
        do {
            try store.mergeArchiveEvents(accountPeerId: 1, events: [event("new-before-conflict", sequence: 4), event("old", sequence: 1, text: "conflict")])
            preconditionFailure("conflict must fail")
        } catch JerkgramCoreError.conflictingEvent(_) { }
        let afterConflict = try store.events(accountPeerId: 1, chatPeerId: nil)
        precondition(afterConflict.count == 3, "validate whole batch before mutation")
        do {
            try store.mergeArchiveEvents(accountPeerId: 1, events: [event("foreign", sequence: 1, account: 99)])
            preconditionFailure("foreign account must fail")
        } catch JerkgramCoreError.accountScopeMismatch(_, _) { }
        // Cold index is an important difference from recovering capture writes.
        let cold = root.appendingPathComponent("cold")
        let file = cold.appendingPathComponent("accounts/1/events.jsonl")
        try manager.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        var data = try JSONEncoder().encode(original); data.append(0x0a)
        try data.write(to: file)
        let reopened = JerkgramJSONLEventStore(rootURL: cold)
        try reopened.mergeArchiveEvents(accountPeerId: 1, events: [original, incoming])
        let coldEvents = try reopened.events(accountPeerId: 1, chatPeerId: nil)
        precondition(coldEvents == [original, incoming], "cold canonical store must be indexed before deduplication")
        print("PASS actual canonical archive merge: cold index, retry, new captures, all-or-nothing conflict validation and account identity")
    }
}
