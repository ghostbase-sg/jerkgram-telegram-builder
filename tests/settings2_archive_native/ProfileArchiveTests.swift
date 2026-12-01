import Foundation
import sqlcipher

@main struct ProfileArchiveTests {
    static func main() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        let key = Data((0..<32).map { UInt8($0) })
        let a = JerkgramProfileHistoryStore(accountPath: root.appendingPathComponent("a").path, accountPeerId: 11, keyData: key)
        let b = JerkgramProfileHistoryStore(accountPath: root.appendingPathComponent("b").path, accountPeerId: 11, keyData: Data(repeating: 9, count: 32))
        precondition(a.open() && b.open())
        precondition(a.observe(.init(peerId: 22, fields: ["name": .init(value: "one"), "about": .init(value: nil)], observedAtMs: 100, source: "test"), enroll: true))
        precondition(a.observePresence(peerId: 22, status: "online", isHidden: false, until: 123, lastActivity: 456, observedAtMs: 200))
        precondition(a.recordGap(droppedCount: 3, observedAtMs: 300))
        let suite = "archive-test-" + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        defaults.set(Data("{\"current\":{\"observedAt\":10,\"displayName\":\"old\"},\"events\":[{\"observedAt\":10,\"displayName\":\"old\"}]}".utf8), forKey: "GhostBase.ProfileHistory.V11G.11.22")
        precondition(a.migrateLegacy(defaults: defaults))
        // More than a page proves bounded pagination across multiple files.
        for i in 0..<300 {
            precondition(a.observe(.init(peerId: 22, fields: ["name": .init(value: "name-\(i)")], observedAtMs: Int64(1000 + i), source: "test"), enroll: false))
        }
        let export = root.appendingPathComponent("export")
        let inventory = try a.archiveExport(directory: export)
        precondition(inventory.version == 1 && inventory.accountPeerId == 11)
        precondition(inventory.tableCounts.count == 7 && inventory.pages.count > 1)
        precondition(inventory.tableCounts["legacy_sources", default: 0] > 0)
        var records: [JerkgramProfileArchiveRecord] = []
        for page in inventory.pages {
            let value = try JSONDecoder().decode([JerkgramProfileArchiveRecord].self, from: Data(contentsOf: export.appendingPathComponent(page.relativePath)))
            precondition(value.count <= 256)
            records += value
        }
        let presence = records.first { $0.table == "presence_events" }!
        precondition(presence.values[5] == .integer(123) && presence.values[6] == .integer(456))
        let watched = records.first { $0.table == "watched" }!
        guard case let .bytes(state) = watched.values[2] else { fatalError("watched state missing") }
        let decodedState = try JSONDecoder().decode([String: JerkgramProfileFieldValue].self, from: state)
        precondition(decodedState["about"] != nil && decodedState["about"]!.value == nil && decodedState["unseenField"] == nil)
        // Destination already has rows and a newer watch state: merge must not
        // overwrite its state or mistake imported observations for new updates.
        precondition(b.observe(.init(peerId: 22, fields: ["name": .init(value: "destination")], observedAtMs: 9999, source: "local"), enroll: true))
        var callbacks = 0
        try b.archiveImport(directory: export, inventory: inventory, commitOtherStores: { callbacks += 1 }, rollbackOtherStores: {})
        let once = root.appendingPathComponent("once")
        let first = try b.archiveExport(directory: once)
        try b.archiveImport(directory: export, inventory: inventory, commitOtherStores: { callbacks += 1 }, rollbackOtherStores: {})
        let twice = try b.archiveExport(directory: root.appendingPathComponent("twice"))
        precondition(first.tableCounts == twice.tableCounts && callbacks == 2)
        // Source export -> destination -> third store -> source import must
        // preserve origin identities through ID remapping, including raw IDs.
        let c = JerkgramProfileHistoryStore(accountPath: root.appendingPathComponent("c").path, accountPeerId: 11, keyData: key)
        precondition(c.open())
        try c.archiveImport(directory: once, inventory: first, commitOtherStores: {}, rollbackOtherStores: {})
        let third = root.appendingPathComponent("third")
        let thirdInventory = try c.archiveExport(directory: third)
        let beforeA = a.counts(peerId: 22)!
        try a.archiveImport(directory: third, inventory: thirdInventory, commitOtherStores: {}, rollbackOtherStores: {})
        precondition(a.counts(peerId: 22)!.snapshots == beforeA.snapshots + 1)
        let wrong = JerkgramProfileHistoryStore(accountPath: root.appendingPathComponent("wrong").path, accountPeerId: 12, keyData: key)
        do {
            try wrong.archiveImport(directory: export, inventory: inventory, commitOtherStores: { fatalError("wrong account mutated") }, rollbackOtherStores: {})
            fatalError("wrong account accepted")
        } catch JerkgramProfileArchiveError.accountMismatch {}
        enum Injected: Error { case failure }
        let rollback = JerkgramProfileHistoryStore(accountPath: root.appendingPathComponent("rollback").path, accountPeerId: 11, keyData: key)
        var rolledBack = false
        do {
            try rollback.archiveImport(directory: export, inventory: inventory, commitOtherStores: { throw Injected.failure }, rollbackOtherStores: { rolledBack = true })
            fatalError("failure injection accepted")
        } catch Injected.failure {}
        precondition(rolledBack)
        let empty = try rollback.archiveExport(directory: root.appendingPathComponent("rollback-export"))
        precondition(empty.tableCounts["events"] == 0 && empty.tableCounts["watched"] == 0)
        // A failure after canonical append must not restore an old snapshot
        // over live captures made before the user retries the same archive.
        let canonical = JerkgramJSONLEventStore(rootURL: root.appendingPathComponent("canonical"))
        func canonicalEvent(_ id: String, sequence: Int64) -> JerkgramCanonicalEvent {
            JerkgramCanonicalEvent(accountPeerId: 11, chatPeerId: 22, eventId: JerkgramEventId(rawValue: id), sequence: sequence, kind: .deletedMessage, senderPeerId: nil, messageNamespace: 0, messageId: nil, observedAtMs: 1, payload: JerkgramEventPayload(text: id))
        }
        let oldEvent = canonicalEvent("existing", sequence: 1)
        let restoredEvent = canonicalEvent("archive", sequence: 2)
        let liveEvent = canonicalEvent("arrived-after-failure", sequence: 3)
        try canonical.append(oldEvent)
        let interrupted = JerkgramProfileHistoryStore(accountPath: root.appendingPathComponent("interrupted").path, accountPeerId: 11, keyData: key)
        do {
            try interrupted.archiveImport(directory: export, inventory: inventory, commitOtherStores: {
                try canonical.mergeArchiveEvents(accountPeerId: 11, events: [oldEvent, restoredEvent])
                throw Injected.failure
            }, rollbackOtherStores: {})
            fatalError("failure injection accepted")
        } catch Injected.failure {}
        try canonical.append(liveEvent)
        try interrupted.archiveImport(directory: export, inventory: inventory, commitOtherStores: {
            try canonical.mergeArchiveEvents(accountPeerId: 11, events: [oldEvent, restoredEvent])
        }, rollbackOtherStores: {})
        let preserved = try canonical.events(accountPeerId: 11, chatPeerId: nil)
        precondition(preserved == [oldEvent, restoredEvent, liveEvent])
        // Destructive tests use only the temporary stores created above.
        let beforeB = b.counts(peerId: 22)!
        let watches = thirdInventory.tableCounts["watched"]
        let clearSuite = "settings2-clear-owned-" + UUID().uuidString
        let clearOwnedDefaults = UserDefaults(suiteName: clearSuite)!
        defer { clearOwnedDefaults.removePersistentDomain(forName: clearSuite) }
        clearOwnedDefaults.set("account A history", forKey: "jerkgram.ProfileHistory.V11G.11.22")
        clearOwnedDefaults.set("account B history", forKey: "jerkgram.ProfileHistory.V11G.12.22")
        clearOwnedDefaults.set("unscoped history", forKey: "jerkgram.ProfileHistory.V11G.22")
        try a.clearHistory(defaults: clearOwnedDefaults)
        precondition(clearOwnedDefaults.object(forKey: "jerkgram.ProfileHistory.V11G.11.22") == nil)
        precondition(clearOwnedDefaults.string(forKey: "jerkgram.ProfileHistory.V11G.12.22") == "account B history")
        precondition(clearOwnedDefaults.string(forKey: "jerkgram.ProfileHistory.V11G.22") == "unscoped history")
        try a.clearHistory(defaults: clearOwnedDefaults)
        let cleared = try a.archiveExport(directory: root.appendingPathComponent("cleared"))
        for table in ["events", "presence_events", "presence_current", "legacy_sources", "gaps"] {
            precondition(cleared.tableCounts[table] == 0)
        }
        precondition(cleared.tableCounts["watched"] == watches)
        precondition(b.counts(peerId: 22)!.snapshots == beforeB.snapshots)
        a.close()
        precondition(a.open())
        let suiteName = "settings2-clear-" + UUID().uuidString
        let clearDefaults = UserDefaults(suiteName: suiteName)!
        defer { clearDefaults.removePersistentDomain(forName: suiteName) }
        clearDefaults.set([["date": 1, "about": "old"]], forKey: "jerkgram.ProfileHistory.V11G.11.22")
        precondition(a.migrateLegacy(defaults: clearDefaults))
        precondition(a.page(peerId: 22, beforeSequence: nil, limit: 64).isEmpty)
        try a.archiveImport(directory: export, inventory: inventory, commitOtherStores: {}, rollbackOtherStores: {})
        precondition(!a.page(peerId: 22, beforeSequence: nil, limit: 64).isEmpty)
        print("PASS profile clear: live encrypted connection, repeat/reopen, watch preservation, account isolation, legacy non-resurrection, explicit archive restore")
        print("PASS actual SQLCipher store logical archive pagination, all tables, NULL semantics, account guard, identities, repeated import and callback rollback")
    }
}
