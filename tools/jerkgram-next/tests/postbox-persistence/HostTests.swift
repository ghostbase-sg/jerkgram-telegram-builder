import Foundation
@testable import Postbox
@testable import TelegramCore
import XCTest

// The device test target uses StateSyncFixture backed by an actual Postbox.
final class StateSyncFixture {
    private var preferences: [ValueBoxKey: Data] = [:]

    init(name: String) throws {}

    func transaction<T>(_ body: @escaping (Transaction) -> T) -> T? {
        let transaction = Transaction(preferences: self.preferences)
        let result = body(transaction)
        self.preferences = transaction.hostSnapshot()
        return result
    }
}

final class HostNextPersistenceCoverageTests: XCTestCase {
    func testOtherNextPreferencesRoundTrip() throws {
        for enabled in [false, true] {
            let intent = JerkgramPreAuthorizationPrivacy(recordId: 31, safeLogin: enabled, testing: false)
            let restored = try XCTUnwrap(PreferencesEntry(intent)?.get(JerkgramPreAuthorizationPrivacy.self))
            XCTAssertEqual(restored.recordId, intent.recordId)
            XCTAssertEqual(restored.safeLogin, enabled)
            XCTAssertEqual(restored.testing, intent.testing)

            let sponsored = JerkgramSponsoredContentSettings(hideSponsoredContent: enabled)
            XCTAssertEqual(PreferencesEntry(sponsored)?.get(JerkgramSponsoredContentSettings.self), sponsored)
        }
        let peer = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(72))
        var progress = JerkgramBotInboxProgress(account: Account(id: AccountRecordId(rawValue: 31), peerId: peer, testingEnvironment: true))
        progress.finished = true
        progress.cursor = JerkgramBotHistoryCursor(pts: 2, qts: 1, date: 3, seq: 4)
        XCTAssertEqual(PreferencesEntry(progress)?.get(JerkgramBotInboxProgress.self), progress)

        var balances = JerkgramVisualBalances()
        balances.stars = .init(enabled: true, amount: "123.45")
        balances.gram = .init(enabled: false, amount: "45.67")
        XCTAssertEqual(PreferencesEntry(balances)?.get(JerkgramVisualBalances.self), balances)

        let revision = LocalSavedTagsRevision(revision: .max)
        XCTAssertEqual(PreferencesEntry(revision)?.get(LocalSavedTagsRevision.self), revision)
    }

    func testArchiveLegacyBucketAndRawItemCacheCopy() throws {
        var bucket = JerkgramMessageArchive()
        for kind: JerkgramArchivedMessage.Kind in [.deletion, .edit] {
            let record = JerkgramArchivedMessage(namespace: 0, id: 8, thread: 2, sender: 9, kind: kind,
                timestamp: 123, revision: 1, text: "retained", media: "photo")
            XCTAssertTrue(bucket.insert(record))
        }
        let entry = try XCTUnwrap(CodableEntry(bucket))
        XCTAssertEqual(CodableEntry(data: entry.data).get(JerkgramMessageArchive.self), bucket)
    }

    func testSavedTagsTableWireTypes() throws {
        let owner = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(72))
        let otherOwner = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(73))
        let message = LocalSavedTagMessage(id: MessageId(peerId: owner, namespace: 0, id: 42), timestamp: 123, threadId: 7)
        let bytes = LocalSavedTagsCodec.message(message, count: 2)
        let decoded = try LocalSavedTagsCodec.message(bytes, owner: owner)
        XCTAssertEqual(decoded.0, message)
        XCTAssertEqual(decoded.1, 2)
        XCTAssertThrowsError(try LocalSavedTagsCodec.message(bytes, owner: otherOwner))
        XCTAssertThrowsError(try LocalSavedTagsCodec.message(Data(bytes.dropLast()), owner: owner))
        let tag = LocalSavedTag(id: "8833354a-c6e9-4c62-9aa3-afbfcb82ffe6", name: "Review", order: 4, count: 2)
        XCTAssertEqual(try LocalSavedTagsCodec.definition(LocalSavedTagsCodec.definition(tag), id: tag.id), tag)
    }
}
