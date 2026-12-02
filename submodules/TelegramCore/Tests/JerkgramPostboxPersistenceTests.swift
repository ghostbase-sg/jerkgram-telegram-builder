import Foundation
import Postbox
import XCTest
@testable import TelegramCore

final class JerkgramPostboxPersistenceTests: XCTestCase {
    func testStoredPrivacyRoundTripsEveryOverrideAndDownloadMode() throws {
        for mode in JerkgramDownloadBoostMode.allCases {
            var settings = JerkgramPrivacySettings()
            for flag in JerkgramPrivacySetting.allCases {
                settings[flag] = !flag.defaultValue
            }
            settings.downloadBoost = mode
            let stored = StoredJerkgramPrivacy(recordId: 31, peerId: 72, testing: true, settings: settings,
                archivePreferencesMigrated: true, productPreferencesMigrated: false, mediaSettingsMigrated: nil)
            let entry = try XCTUnwrap(PreferencesEntry(stored))
            let restored = try XCTUnwrap(PreferencesEntry(data: entry.data).get(StoredJerkgramPrivacy.self))
            XCTAssertEqual(restored.recordId, 31)
            XCTAssertEqual(restored.peerId, 72)
            XCTAssertTrue(restored.testing)
            XCTAssertEqual(restored.settings, settings)
            XCTAssertEqual(restored.archivePreferencesMigrated, true)
            XCTAssertEqual(restored.productPreferencesMigrated, false)
            XCTAssertNil(restored.mediaSettingsMigrated)
        }
    }

    func testOldDefaultPrivacyEntryCanBeReadWithoutDecodingItsDictionary() throws {
        struct OldSettings: Encodable {
            let overrides: [String: Bool] = [:]
        }
        struct OldEntry: Encodable {
            let recordId: Int64 = 31
            let peerId: Int64 = 72
            let testing = false
            let settings = OldSettings()
        }
        let entry = try XCTUnwrap(PreferencesEntry(OldEntry()))
        let restored = try XCTUnwrap(entry.get(StoredJerkgramPrivacy.self))
        XCTAssertEqual(restored.settings, JerkgramPrivacySettings())
        XCTAssertNil(restored.archivePreferencesMigrated)
        XCTAssertNil(restored.productPreferencesMigrated)
        XCTAssertNil(restored.mediaSettingsMigrated)
    }

    func testAuthorizedBootstrapCommitsSafeLoginForTheMatchingAccount() throws {
        let fixture = try StateSyncFixture(name: "jerkgram-privacy-bootstrap")
        let recordId = AccountRecordId(rawValue: 31)
        let peer = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(72))
        let bootstrapped = try XCTUnwrap(fixture.transaction { transaction in
            transaction.updatePreferencesEntry(key: JerkgramPreAuthorizationPrivacy.key, { _ in
                PreferencesEntry(JerkgramPreAuthorizationPrivacy(recordId: recordId.int64, safeLogin: true, testing: true))
            })
            return JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: recordId, peerId: peer, testing: true, supplementary: false)
        })
        XCTAssertEqual(bootstrapped, JerkgramPrivacySettings.safeLogin(enabled: true))

        let result = try XCTUnwrap(fixture.transaction { transaction in
            return (
                JerkgramAccountPrivacy.read(transaction: transaction, recordId: recordId, peerId: peer, testing: true),
                JerkgramAccountPrivacy.read(transaction: transaction, recordId: AccountRecordId(rawValue: 32), peerId: peer, testing: true),
                JerkgramAccountPrivacy.read(transaction: transaction, recordId: recordId, peerId: peer, testing: false),
                transaction.getPreferencesEntry(key: JerkgramPreAuthorizationPrivacy.key)
            )
        })
        XCTAssertEqual(result.0, bootstrapped)
        XCTAssertNil(result.1)
        XCTAssertNil(result.2)
        XCTAssertNil(result.3)
    }

    func testArchiveRetentionRoundTripsPerChatOverrides() throws {
        let defaults = JerkgramArchiveRetention()
        XCTAssertEqual(PreferencesEntry(defaults)?.get(JerkgramArchiveRetention.self), defaults)
        var retention = defaults
        retention.account.history = .forever
        retention.account.media = .unlimited
        retention.overrides["72"] = .init(capture: false, history: .days7, media: .disabled)
        retention.overrides["73"] = .init(capture: true)
        XCTAssertEqual(PreferencesEntry(retention)?.get(JerkgramArchiveRetention.self), retention)
    }

    func testArchiveRecordAndMetadataRoundTripThroughItemCacheCodec() throws {
        var record = JerkgramArchivedMessage(namespace: 0, id: 8, thread: 2, sender: 9, kind: .deletion,
            timestamp: 123, revision: nil, text: "retained", media: "photo")
        record.textEntities = Data([1, 2, 3])
        record.contentSignature = Data([4, 5])
        record.retainedFile = "legacy-name"
        record.retainedBytes = 17
        record.importedMediaReference = false
        record.legacyEventId = "legacy"
        record.legacyObservedAtMs = 123_001
        record.originalTimestamp = 122
        record.originalStableId = .max
        record.mediaOmission = .budget
        XCTAssertEqual(CodableEntry(record)?.get(JerkgramArchivedMessage.self), record)
        XCTAssertEqual(CodableEntry(JerkgramArchiveScalar(value: Int64.max))?.get(JerkgramArchiveScalar.self)?.value, Int64.max)
        let jsonLine = try JerkgramLegacyArchive.encode(record, account: 31, peer: 72, id: "local")
        let exported = try XCTUnwrap(JerkgramLegacyArchive.decode(jsonLine, account: 31).first?.record)
        XCTAssertEqual(exported.originalStableId, record.originalStableId)
        XCTAssertEqual(exported.mediaOmission, record.mediaOmission)
        XCTAssertEqual(exported.kind, record.kind)
    }

    func testDefaultFolderOrderReadsExistingKeyedArray() throws {
        struct OldOrder: Encodable { let ids: [Int32] }
        let entry = try XCTUnwrap(PreferencesEntry(OldOrder(ids: [8, 0, 7, 8])))
        XCTAssertEqual(entry.get(JerkgramDefaultFolderOrder.self)?.ids, [8, 0, 7])
        let updated = JerkgramDefaultFolderOrder(ids: [0, 1, 7])
        XCTAssertEqual(PreferencesEntry(updated)?.get(JerkgramDefaultFolderOrder.self), updated)
    }
}
