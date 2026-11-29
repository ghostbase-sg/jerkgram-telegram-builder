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
    precondition(history.records.count == 64 && history.records.first?.id == 16)
    print("Archive, retry, retention, portable reply and legacy ownership: 15 checks passed")
}
