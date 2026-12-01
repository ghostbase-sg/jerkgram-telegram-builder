import Foundation

func runArchiveChecks() {
    var history = JerkgramMessageArchive()
    let edit = JerkgramArchivedMessage(namespace: 0, id: 7, thread: nil, sender: 9, kind: .edit, timestamp: 99, revision: 4, text: "before", media: nil)
    let deletion = JerkgramArchivedMessage(namespace: 0, id: 7, thread: nil, sender: 9, kind: .deletion, timestamp: 100, revision: nil, text: "after 😀", media: nil)
    precondition(history.insert(edit))
    var replay = edit
    replay.timestamp += 5
    precondition(!history.insert(replay))
    var distinctEdit = edit
    distinctEdit.contentSignature = Data([1])
    precondition(history.insert(distinctEdit))
    precondition(history.insert(deletion))
    precondition(history.deleted(namespace: 0, id: 7, thread: nil, now: 101) == deletion)
    precondition(history.deleted(namespace: 0, id: 7, thread: 5, now: 101) == nil)
    precondition(JerkgramMessageArchive.portableReply(text: "answer", quoted: deletion.text) == "answer\n\n↪ after 😀")
    precondition(JerkgramMessageArchive.portableReply(text: String(repeating: "a", count: 4096), quoted: "x") == nil)
    let data = try! JSONEncoder().encode(history)
    precondition(try! JSONDecoder().decode(JerkgramMessageArchive.self, from: data) == history)
    history.prune(now: 100 + JerkgramMessageArchive.retention)
    precondition(history.records.isEmpty)
    let legacy = Data("""
    {"schemaVersion":1,"accountPeerId":7,"chatPeerId":13,"kind":"editedMessage","messageNamespace":0,"messageId":42,"senderPeerId":8,"observedAtMs":100000,"payload":{"text":"new","previousText":"old","mediaRelativePath":"../../outside"}}
    """.utf8)
    let imported = try! JerkgramLegacyArchive.decode(legacy, account: 7)
    precondition(imported.count == 1 && imported[0].peer == 13 && imported[0].record.text == "old" && imported[0].record.media == nil)
    precondition((try? JerkgramLegacyArchive.decode(legacy, account: 8)) == nil)
    let array = Data("[".utf8) + legacy + Data("]".utf8)
    precondition(try! JerkgramLegacyArchive.decode(array, account: 7).first?.record == imported[0].record)
    var oldPrivacy = JerkgramPrivacySettings()
    oldPrivacy[.online] = true
    oldPrivacy.importLegacyArchive(peerId: 7, isTesting: false) { key in
        precondition(!key.contains("GhostMode"))
        return key.hasSuffix("SaveDeleted") ? false : nil
    }
    precondition(oldPrivacy[.online] && !oldPrivacy[.archiveDeleted] && oldPrivacy[.archiveEdits])
    for index in 0 ..< 80 {
        history.insert(JerkgramArchivedMessage(namespace: 0, id: Int32(index), thread: nil, sender: nil, kind: .deletion,
            timestamp: Int64(index), revision: nil, text: "", media: nil))
    }
    precondition(history.records.count == 80 && history.records.first?.id == 0)
    print("Archive, retry, retention, portable reply and legacy ownership: 15 checks passed")
}

func runArchiveRetentionChecks() {
    let day: Int64 = 86400
    var configuration = JerkgramArchiveRetention()
    configuration.account.history = .forever
    precondition(configuration.policy(for: 41).history.includes(0, now: 500 * day))
    configuration.overrides["41"] = JerkgramArchiveRetention.Override(capture: false, history: .days7, media: .megabytes250)
    precondition(!configuration.captureEnabled(for: 41))
    precondition(configuration.captureEnabled(for: 42))
    precondition(!configuration.policy(for: 41).history.includes(0, now: 8 * day))
    precondition(configuration.policy(for: 41).history.includes(day, now: 8 * day))
    precondition(configuration.policy(for: 41).media.bytes == 250 * 1_048_576)
    precondition(JerkgramArchiveMediaLimit.unlimited.bytes == nil)
    precondition(!JerkgramArchiveHistoryDuration.disabled.includes(day, now: day))
    let encoded = try! JSONEncoder().encode(configuration)
    precondition(try! JSONDecoder().decode(JerkgramArchiveRetention.self, from: encoded) == configuration)
    let legacy = Data("""
    {"schemaVersion":1,"accountPeerId":27,"accountPolicy":{"historyDuration":"days90","mediaByteLimit":"gigabytes2","archiveSecretChats":false},"chatOverrides":[{"chatPeerId":41,"captureEnabled":false,"historyDuration":"forever"}]}
    """.utf8)
    let migrated = try! JerkgramArchiveRetention.decodeLegacy(legacy, account: 27)
    precondition(migrated.account.history == .days90 && migrated.policy(for: 41).history == .forever && !migrated.captureEnabled(for: 41))
    precondition((try? JerkgramArchiveRetention.decodeLegacy(legacy, account: 99)) == nil)
    print("Archive retention, peer overrides and budgets: 11 checks passed")
}

func runArchiveMediaChecks() {
    let fm = FileManager.default
    let root = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
    defer { try? fm.removeItem(at: root) }
    let first = root.appendingPathComponent("first/media", isDirectory: true)
    let other = root.appendingPathComponent("other/media", isDirectory: true)
    try! fm.createDirectory(at: first, withIntermediateDirectories: true)
    let source = first.appendingPathComponent("cached")
    let bytes = Data(repeating: 37, count: 1024 * 1024 + 1)
    try! bytes.write(to: source)
    precondition(JerkgramArchiveMediaFiles.size(source.path) == Int64(bytes.count))
    precondition(JerkgramArchiveMediaFiles.retain(source.path, root: first.path, name: "5-0-7"))
    precondition(JerkgramArchiveMediaFiles.retain(source.path, root: first.path, name: "5-0-7"))
    try! fm.removeItem(at: source)
    let link = JerkgramArchiveMediaFiles.url(root: first.path, name: "5-0-7")!
    precondition(try! Data(contentsOf: link) == bytes)
    let unrelated = JerkgramArchiveMediaFiles.url(root: other.path, name: "5-0-7")!
    precondition(!fm.fileExists(atPath: unrelated.path))
    precondition(JerkgramArchiveMediaFiles.url(root: first.path, name: "../outside") == nil)
    precondition(!JerkgramArchiveMediaLimit.megabytes250.admits(11, retained: (250 * 1_048_576) - 10))
    precondition(JerkgramArchiveMediaLimit.megabytes250.admits(10, retained: (250 * 1_048_576) - 10))

    var record = JerkgramArchivedMessage(namespace: 0, id: 7, thread: 18, sender: 3, kind: .deletion,
        timestamp: 10, revision: nil, text: "retained", media: "image/jpeg")
    record.originalTimestamp = 4
    record.originalStableId = 92
    record.retainedFile = "41-0-7.jpg"
    record.retainedBytes = 17
    record.textEntities = Data([1, 2, 3])
    let encoded = try! JerkgramLegacyArchive.encode(record, account: 27, peer: 41, id: "synthetic-event")
    let decoded = try! JerkgramLegacyArchive.decode(encoded, account: 27)
    precondition(decoded.count == 1 && decoded[0].peer == 41 && decoded[0].record == record)
    let edits = Data("""
    {"schemaVersion":1,"accountPeerId":27,"chatPeerId":41,"eventId":"first","kind":"editedMessage","messageNamespace":0,"messageId":7,"observedAtMs":10001,"payload":{"previousText":"old"}}
    {"schemaVersion":1,"accountPeerId":27,"chatPeerId":41,"eventId":"second","kind":"editedMessage","messageNamespace":0,"messageId":7,"observedAtMs":10002,"payload":{"previousText":"old"}}
    """.utf8)
    let importedEdits = try! JerkgramLegacyArchive.decode(edits, account: 27)
    precondition(importedEdits.count == 2 && !importedEdits[0].record.matches(importedEdits[1].record))
    for edit in importedEdits {
        let roundTrip = try! JerkgramLegacyArchive.encode(edit.record, account: 27, peer: edit.peer, id: "local-key")
        precondition(try! JerkgramLegacyArchive.decode(roundTrip, account: 27).first?.record == edit.record)
    }
    let legacyDir = first.appendingPathComponent("ghostbase-deleted-media/41_0_7", isDirectory: true)
    try! fm.createDirectory(at: legacyDir, withIntermediateDirectories: true)
    try! bytes.write(to: legacyDir.appendingPathComponent("picture.jpg"))
    try! fm.createSymbolicLink(at: legacyDir.appendingPathComponent("outside"), withDestinationURL: link)
    precondition(JerkgramArchiveMediaFiles.legacyFiles(root: first.path, peer: 41, namespace: 0, id: 7).map(\.lastPathComponent) == ["picture.jpg"])
    precondition(JerkgramArchiveMediaFiles.legacyFiles(root: other.path, peer: 41, namespace: 0, id: 7).isEmpty)
    let backup = root.appendingPathComponent("large.jsonl")
    let repeated = Data(Array(repeating: encoded, count: 40000).joined())
    try! repeated.write(to: backup)
    let reader = try! JerkgramArchiveJSONLinesReader(url: backup)
    var total = 0
    while let batch = try! reader.nextBatch() {
        total += try! JerkgramLegacyArchive.decode(batch, account: 27).count
    }
    precondition(total == 40000 && repeated.count > 4 * 1024 * 1024)
    try! reader.rewind()
    precondition(try! reader.nextBatch() != nil)
    precondition(JerkgramArchiveMediaFiles.url(root: first.path, name: "5-0-7.jpg")?.pathExtension == "jpg")
    precondition(JerkgramArchiveMediaFiles.url(root: first.path, name: "5-0-7...jpg") == nil)
    print("Archive hardlink, isolation, media budgets and legacy export: 15 checks passed")
}
