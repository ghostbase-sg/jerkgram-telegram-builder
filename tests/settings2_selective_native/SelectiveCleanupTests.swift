import Foundation

@main struct SelectiveCleanupTests {
    static func main() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        func event(_ id: String, account: Int64 = 11, kind: JerkgramEventKind, media: String? = nil) -> JerkgramCanonicalEvent {
            JerkgramCanonicalEvent(accountPeerId: account, chatPeerId: 22, eventId: .init(rawValue: id), sequence: 1,
                kind: kind, senderPeerId: 33, messageNamespace: 0, messageId: 44, observedAtMs: 123,
                payload: .init(text: id, previousText: "previous", mediaKind: media == nil ? nil : "image",
                    mediaRelativePath: media, mediaByteCount: media == nil ? nil : 3))
        }
        let original = [event("message", kind: .deletedMessage, media: "accounts/11/media/test.bin"),
                        event("edit", kind: .editedMessage), event("reply", kind: .deletedReply),
                        event("profile", kind: .profileSnapshot), event("presence", kind: .presence),
                        event("gift", kind: .gift), event("channel", kind: .personalChannel),
                        event("media", kind: .recoveredMedia, media: "accounts/11/media/test.bin")]
        for mask in 0..<8 {
            let directory = root.appendingPathComponent(String(mask))
            let store = JerkgramJSONLEventStore(rootURL: directory)
            try store.appendBatch(original)
            let foreign = event("foreign", account: 12, kind: .deletedMessage)
            try store.append(foreign)
            let media = directory.appendingPathComponent("accounts/11/media/test.bin")
            try FileManager.default.createDirectory(at: media.deletingLastPathComponent(), withIntermediateDirectories: true)
            try Data([1, 2, 3]).write(to: media)
            let selected = Set(JerkgramLocalDataCategory.allCases.enumerated().compactMap { index, value in
                mask & (1 << index) != 0 ? value : nil
            })
            try JerkgramSelectiveCleanup.apply(accountPeerId: 11, categories: selected, store: store, rootURL: directory)
            let after = try JerkgramJSONLEventStore(rootURL: directory).events(accountPeerId: 11, chatPeerId: nil)
            let foreignAfter = try store.events(accountPeerId: 12, chatPeerId: nil)
            precondition(foreignAfter == [foreign])
            precondition(FileManager.default.fileExists(atPath: media.path) == !selected.contains(.media))
            if selected.contains(.messages) {
                precondition(!after.contains { [.deletedMessage, .editedMessage, .deletedReply].contains($0.kind) })
                if !selected.contains(.media) {
                    let retained = after.first { $0.eventId.rawValue == "message" }!
                    precondition(retained.kind == .recoveredMedia && retained.payload.text == nil && retained.messageId == 44)
                }
            } else {
                precondition(after.contains { $0.eventId.rawValue == "message" && $0.payload.text == "message" })
            }
            precondition(after.contains { $0.kind == .profileSnapshot } == !selected.contains(.profiles))
            if selected.contains(.media) { precondition(after.allSatisfy { $0.payload.mediaRelativePath == nil }) }
            try JerkgramSelectiveCleanup.apply(accountPeerId: 11, categories: selected, store: store, rootURL: directory)
            let repeated = try store.events(accountPeerId: 11, chatPeerId: nil)
            precondition(repeated == after)
            do {
                _ = try JerkgramSelectiveCleanup.retainedEvents([foreign], accountPeerId: 11, categories: selected)
                preconditionFailure("cross-account input accepted")
            } catch JerkgramCoreError.accountScopeMismatch(_, _) {}
        }
        let outside = root.appendingPathComponent("outside")
        try FileManager.default.createDirectory(at: outside, withIntermediateDirectories: true)
        let sentinel = outside.appendingPathComponent("sentinel")
        try Data([9]).write(to: sentinel)
        let link = root.appendingPathComponent("link")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: outside)
        do { try JerkgramSelectiveCleanup.removeFiles(in: link, ownedRoot: root); preconditionFailure("symlink root accepted") }
        catch JerkgramSelectiveCleanupError.unsafeDirectory {}
        let sentinelData = try Data(contentsOf: sentinel)
        precondition(sentinelData == Data([9]))
        let result = try JerkgramCaptureRecorder.withFlushedWrites {
            try JerkgramCaptureRecorder.withFlushedWrites { 42 }
        }
        precondition(result == 42)
        print("PASS selective cleanup: all 8 category combinations, retained media identity, relaunch, repeat, account isolation, symlinks, recorder queue reentry")
    }
}
