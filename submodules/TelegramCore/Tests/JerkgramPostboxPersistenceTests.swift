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
        let first = try StateSyncFixture(name: "jerkgram-privacy-bootstrap")
        let second = try StateSyncFixture(name: "jerkgram-privacy-other-account")
        let account = AccountRecordId(rawValue: 31)
        let otherAccount = AccountRecordId(rawValue: 32)
        let peer = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(72))
        let otherPeer = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(73))

        for enabled in [true, false] {
            let bootstrapped = try XCTUnwrap(first.transaction { transaction in
                transaction.updatePreferencesEntry(key: JerkgramPreAuthorizationPrivacy.key, { _ in
                    PreferencesEntry(JerkgramPreAuthorizationPrivacy(recordId: account.int64, safeLogin: enabled, testing: true))
                })
                return JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: account, peerId: peer, testing: true, supplementary: false)
            })
            XCTAssertEqual(bootstrapped, JerkgramPrivacySettings.safeLogin(enabled: enabled))

            let switched = try XCTUnwrap(second.transaction { transaction in
                return JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: otherAccount, peerId: otherPeer, testing: true, supplementary: false)
            })
            XCTAssertEqual(switched, JerkgramPrivacySettings())

            let reopened = try XCTUnwrap(first.transaction { transaction in
                return (
                    JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: account, peerId: peer, testing: true, supplementary: false),
                    JerkgramAccountPrivacy.read(transaction: transaction, recordId: otherAccount, peerId: peer, testing: true),
                    JerkgramAccountPrivacy.read(transaction: transaction, recordId: account, peerId: otherPeer, testing: true),
                    JerkgramAccountPrivacy.read(transaction: transaction, recordId: account, peerId: peer, testing: false),
                    transaction.getPreferencesEntry(key: JerkgramPreAuthorizationPrivacy.key)
                )
            })
            XCTAssertEqual(reopened.0, bootstrapped)
            XCTAssertNil(reopened.1)
            XCTAssertNil(reopened.2)
            XCTAssertNil(reopened.3)
            XCTAssertNil(reopened.4)
        }
    }

    func testLegacyMigrationIsCommittedOnceAndSupplementaryBootstrapDoesNotWrite() throws {
        let fixture = try StateSyncFixture(name: "jerkgram-privacy-migration")
        let suite = "jerkgram-privacy-migration-\(UUID().uuidString)"
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let account = AccountRecordId(rawValue: 31)
        let peer = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(72))
        let prefix = "jerkgram.account.\(peer.toInt64()).setting.jerkgram."
        defaults.set(false, forKey: prefix + JerkgramPrivacySetting.archiveDeleted.rawValue)
        defaults.set(true, forKey: prefix + JerkgramPrivacySetting.localPremium.rawValue)
        defaults.set(false, forKey: prefix + JerkgramPrivacySetting.mediaGlass.rawValue)
        defaults.set("maximum", forKey: prefix + "DownloadBoost.Mode")
        defaults.set(true, forKey: prefix + JerkgramPrivacySetting.hideOwnPhone.rawValue)
        defaults.set(false, forKey: prefix + JerkgramPrivacySetting.showProfileDatacenter.rawValue)

        let initial = StoredJerkgramPrivacy(recordId: account.int64, peerId: peer.toInt64(), testing: false,
            settings: .safeLogin(enabled: true), archivePreferencesMigrated: nil, productPreferencesMigrated: nil, mediaSettingsMigrated: nil)
        let supplementary = try XCTUnwrap(fixture.transaction { transaction in
            transaction.updatePreferencesEntry(key: JerkgramAccountPrivacy.key, { _ in PreferencesEntry(initial) })
            let settings = JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: account, peerId: peer, testing: false, supplementary: true, legacyDefaults: defaults)
            return (settings, transaction.getPreferencesEntry(key: JerkgramAccountPrivacy.key))
        })
        XCTAssertEqual(supplementary.0, initial.settings)
        XCTAssertEqual(supplementary.1, PreferencesEntry(initial))

        let migrated = try XCTUnwrap(fixture.transaction { transaction in
            JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: account, peerId: peer, testing: false, supplementary: false, legacyDefaults: defaults)
        })
        XCTAssertTrue(migrated[.readMessages])
        XCTAssertFalse(migrated[.archiveDeleted])
        XCTAssertTrue(migrated[.localPremium])
        XCTAssertFalse(migrated[.mediaGlass])
        XCTAssertEqual(migrated.downloadBoost, .maximum)
        XCTAssertTrue(migrated[.hideOwnPhone])
        XCTAssertFalse(migrated[.showProfileDatacenter])
        defaults.removePersistentDomain(forName: suite)
        defaults.set(true, forKey: prefix + JerkgramPrivacySetting.archiveDeleted.rawValue)
        defaults.set("off", forKey: prefix + "DownloadBoost.Mode")

        let reopened = try XCTUnwrap(fixture.transaction { transaction in
            let snapshot = JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: account, peerId: peer, testing: false, supplementary: false, legacyDefaults: defaults)
            let stored = transaction.getPreferencesEntry(key: JerkgramAccountPrivacy.key)?.get(StoredJerkgramPrivacy.self)
            return (snapshot, stored)
        })
        XCTAssertEqual(reopened.0, migrated)
        XCTAssertEqual(reopened.1?.settings, migrated)
        XCTAssertEqual(reopened.1?.archivePreferencesMigrated, true)
        XCTAssertEqual(reopened.1?.productPreferencesMigrated, true)
        XCTAssertEqual(reopened.1?.mediaSettingsMigrated, true)
        XCTAssertEqual(reopened.1?.profilePreferencesMigrated, true)
    }

    func testAllProfileFlagsMigrateOnceForFreshAndExistingRecords() throws {
        for hasStoredRecord in [false, true] {
            for testing in [false, true] {
                let fixture = try StateSyncFixture(name: "jerkgram-profile-migration")
                let suite = "jerkgram-profile-\(UUID().uuidString)"
                let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
                defer { defaults.removePersistentDomain(forName: suite) }
                let record = AccountRecordId(rawValue: 31)
                let peer = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(72))
                let prefix = "jerkgram.account.\(peer.toInt64()).setting.jerkgram."
                let flags = JerkgramPrivacySetting.profileSettings + JerkgramPrivacySetting.profileBackdropSettings
                for flag in flags {
                    defaults.set(!flag.defaultValue, forKey: prefix + flag.rawValue)
                }

                let old = StoredJerkgramPrivacy(recordId: record.int64, peerId: peer.toInt64(), testing: testing,
                    settings: .safeLogin(enabled: true), archivePreferencesMigrated: true, productPreferencesMigrated: true,
                    mediaSettingsMigrated: true)
                let supplementary = try XCTUnwrap(fixture.transaction { transaction in
                    if hasStoredRecord {
                        transaction.updatePreferencesEntry(key: JerkgramAccountPrivacy.key, { _ in PreferencesEntry(old) })
                    }
                    let snapshot = JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: record, peerId: peer,
                        testing: testing, supplementary: true, legacyDefaults: defaults)
                    return (snapshot, transaction.getPreferencesEntry(key: JerkgramAccountPrivacy.key))
                })
                XCTAssertEqual(supplementary.1, hasStoredRecord ? PreferencesEntry(old) : nil)
                for flag in flags {
                    // A fresh supplementary account may read scoped legacy values in memory.
                    XCTAssertEqual(supplementary.0[flag], hasStoredRecord || testing ? flag.defaultValue : !flag.defaultValue)
                }

                let migrated = try XCTUnwrap(fixture.transaction { transaction in
                    JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: record, peerId: peer,
                        testing: testing, supplementary: false, legacyDefaults: defaults)
                })
                for flag in flags {
                    XCTAssertEqual(migrated[flag], testing ? flag.defaultValue : !flag.defaultValue)
                    defaults.set(flag.defaultValue, forKey: prefix + flag.rawValue)
                }
                XCTAssertEqual(migrated[.readMessages], hasStoredRecord)
                let reopened = try XCTUnwrap(fixture.transaction { transaction in
                    let snapshot = JerkgramAccountPrivacy.bootstrap(transaction: transaction, recordId: record, peerId: peer,
                        testing: testing, supplementary: false, legacyDefaults: defaults)
                    let saved = transaction.getPreferencesEntry(key: JerkgramAccountPrivacy.key)?.get(StoredJerkgramPrivacy.self)
                    return (snapshot, saved)
                })
                XCTAssertEqual(reopened.0, migrated)
                XCTAssertEqual(reopened.1?.settings, migrated)
                XCTAssertEqual(reopened.1?.profilePreferencesMigrated, true)
                XCTAssertEqual(reopened.1?.profileBackdropMigrated, true)
            }
        }
    }

    func testProfileIdentifierMatchesPublicPeerKinds() {
        let id = PeerId.Id._internalFromInt64Value(1_234_567_890)
        XCTAssertEqual(JerkgramProfileMetadata.displayIdentifier(PeerId(namespace: Namespaces.Peer.CloudUser, id: id)), "1234567890")
        XCTAssertEqual(JerkgramProfileMetadata.displayIdentifier(PeerId(namespace: Namespaces.Peer.CloudGroup, id: id)), "1234567890")
        XCTAssertEqual(JerkgramProfileMetadata.displayIdentifier(PeerId(namespace: Namespaces.Peer.CloudChannel, id: id)), "-1001234567890")
        XCTAssertNil(JerkgramProfileMetadata.displayIdentifier(PeerId(namespace: Namespaces.Peer.SecretChat, id: id)))
        XCTAssertNil(JerkgramProfileMetadata.displayIdentifier(PeerId(namespace: Namespaces.Peer.Empty, id: id)))
    }

    func testLocalAppearanceKeepsBuild183FieldsThroughColorEdit() throws {
        var old = JerkgramLocalAppearanceSettings(owner: 31, peer: 72, testing: false)
        old.revision = 8
        old.colorOverrides = nil
        old.emojiEnabled = true
        old.emojiFileId = 555
        old.emojiExpiration = 900
        let legacy = PostboxEncoder()
        legacy.encodeObjectWithEncoder(old, encoder: { fields in
            fields.encodeInt32(1, forKey: "schema")
            fields.encodeInt64(31, forKey: "owner")
            fields.encodeInt64(72, forKey: "peer")
            fields.encodeBool(false, forKey: "testing")
            fields.encodeInt64(8, forKey: "revision")
            fields.encodeBool(false, forKey: "enabled")
            fields.encodeBool(true, forKey: "emojiEnabled")
            fields.encodeInt64(555, forKey: "emojiFileId")
            fields.encodeInt32(900, forKey: "emojiExpiration")
            fields.encodeBool(false, forKey: "colorsEnabled")
        }, forKey: "_")
        let loaded = try XCTUnwrap(PreferencesEntry(data: legacy.makeData()).get(JerkgramLocalAppearanceSettings.self))
        XCTAssertEqual(loaded, old)
        XCTAssertTrue(loaded.belongsTo(owner: 31, peer: 72, testing: false))
        XCTAssertFalse(loaded.belongsTo(owner: 32, peer: 72, testing: false))
        XCTAssertFalse(loaded.belongsTo(owner: 31, peer: 73, testing: false))
        XCTAssertFalse(loaded.belongsTo(owner: 31, peer: 72, testing: true))
        let edited = try XCTUnwrap(loaded.updating(colorsEnabled: true, nameColor: .set(4), profileColor: .set(9), replyEmoji: .set(33), profileEmoji: .set(66)))
        XCTAssertTrue(edited.colorsEnabled)
        XCTAssertFalse(loaded.overrides(.name))
        XCTAssertTrue(loaded.overrides(.profile))
        XCTAssertTrue(loaded.overrides(.replyEmoji))
        XCTAssertTrue(loaded.overrides(.profileEmoji))
        XCTAssertEqual(edited.revision, 9)
        XCTAssertEqual(edited.emojiFileId, loaded.emojiFileId)
        XCTAssertEqual(edited.emojiExpiration, loaded.emojiExpiration)
        XCTAssertTrue(edited.emojiEnabled)
        XCTAssertEqual(PreferencesEntry(edited)?.get(JerkgramLocalAppearanceSettings.self), edited)
        XCTAssertNil(edited.updating(nameColor: .set(-1)))
        XCTAssertEqual(edited.updating(nameColor: .set(4)), edited)
    }

    func testLegacyNameColorCanBeClearedWithoutChangingTheOtherOverrides() throws {
        let wire = PostboxEncoder()
        let schema = JerkgramLocalAppearanceSettings(owner: 31, peer: 72, testing: false)
        wire.encodeObjectWithEncoder(schema, encoder: { fields in
            fields.encodeInt32(1, forKey: "schema")
            fields.encodeInt64(31, forKey: "owner")
            fields.encodeInt64(72, forKey: "peer")
            fields.encodeBool(false, forKey: "testing")
            fields.encodeInt64(12, forKey: "revision")
            fields.encodeBool(false, forKey: "enabled")
            fields.encodeBool(false, forKey: "emojiEnabled")
            fields.encodeBool(true, forKey: "colorsEnabled")
            fields.encodeInt32(4, forKey: "nameColor")
            fields.encodeInt64(55, forKey: "profileEmoji")
        }, forKey: "_")
        let legacy = try XCTUnwrap(PreferencesEntry(data: wire.makeData()).get(JerkgramLocalAppearanceSettings.self))
        XCTAssertNil(legacy.colorOverrides)
        XCTAssertEqual(legacy.mode(for: .name), .override)

        var current = legacy
        let edits: [(JerkgramAppearanceEdit<Int32>, JerkgramAppearanceFieldMode, Int32?)] = [
            (.set(nil), .clear, nil), (.inherit, .inherit, nil), (.set(9), .override, 9), (.set(nil), .clear, nil)
        ]
        for (edit, mode, value) in edits {
            let edited = try XCTUnwrap(current.updating(nameColor: edit))
            current = try XCTUnwrap(PreferencesEntry(edited)?.get(JerkgramLocalAppearanceSettings.self))
            XCTAssertEqual(current.mode(for: .name), mode)
            XCTAssertEqual(current.nameColor, value)
            XCTAssertEqual(current.mode(for: .profile), .clear)
            XCTAssertEqual(current.mode(for: .replyEmoji), .clear)
            XCTAssertEqual(current.profileEmoji, 55)
        }
    }

    func testLocalAppearanceRoundTripsInheritedClearedAndDisabledColors() throws {
        let initial = JerkgramLocalAppearanceSettings(owner: 31, peer: 72, testing: false)
        let first = try XCTUnwrap(initial.updating(colorsEnabled: true, profileEmoji: .set(55)))
        XCTAssertFalse(first.overrides(.name))
        XCTAssertFalse(first.overrides(.profile))
        XCTAssertFalse(first.overrides(.replyEmoji))
        XCTAssertTrue(first.overrides(.profileEmoji))
        let cleared = try XCTUnwrap(first.updating(profileColor: .set(nil)))
        let stored = try XCTUnwrap(PreferencesEntry(cleared)?.get(JerkgramLocalAppearanceSettings.self))
        XCTAssertTrue(stored.overrides(.profile))
        XCTAssertNil(stored.profileColor)
        XCTAssertEqual(stored.profileEmoji, 55)
        let inherited = try XCTUnwrap(stored.updating(profileColor: .inherit))
        XCTAssertFalse(inherited.overrides(.profile))
        XCTAssertEqual(inherited.profileEmoji, 55)
        let disabled = try XCTUnwrap(inherited.updating(colorsEnabled: false))
        let reopened = try XCTUnwrap(PreferencesEntry(disabled)?.get(JerkgramLocalAppearanceSettings.self))
        XCTAssertFalse(reopened.colorsEnabled)
        XCTAssertEqual(reopened.profileEmoji, 55)
        let reenabled = try XCTUnwrap(reopened.updating(colorsEnabled: true))
        XCTAssertTrue(reenabled.overrides(.profileEmoji))
        XCTAssertFalse(reenabled.overrides(.profile))
        XCTAssertEqual(reenabled.profileEmoji, 55)
    }

    func testLocalEmojiExpiryAndFallbackSurvivePostboxRoundTrip() throws {
        let first = JerkgramLocalAppearanceSettings(owner: 31, peer: 72, testing: false)
        let status = JerkgramLocalEmojiStatus(fileId: 99, expirationDate: 900)
        let selected = try XCTUnwrap(first.updating(emojiStatus: .set(status)))
        let reopened = try XCTUnwrap(PreferencesEntry(selected)?.get(JerkgramLocalAppearanceSettings.self))
        guard case let .status(projection) = reopened.emojiProjection else {
            return XCTFail("Expected the selected status")
        }
        XCTAssertEqual(projection, status)
        XCTAssertTrue(projection.isActive(at: 899.999))
        XCTAssertFalse(projection.isActive(at: 900))
        XCTAssertFalse(projection.isActive(at: 950))
        XCTAssertTrue(JerkgramLocalEmojiStatus(fileId: 99, expirationDate: nil).isActive(at: 950))
        let disabled = try XCTUnwrap(reopened.updating(replyEmoji: .set(17), emojiStatus: .inherit))
        XCTAssertEqual(disabled.emojiProjection, .inherit)
        XCTAssertEqual(disabled.emojiFileId, 99)
        XCTAssertEqual(disabled.emojiExpiration, 900)
        XCTAssertTrue(disabled.overrides(.replyEmoji))
    }

    func testEveryLocalFieldCanInheritOverrideOrClear() throws {
        let initial = JerkgramLocalAppearanceSettings(owner: 2, peer: 5, testing: false)
        let override = try XCTUnwrap(initial.updating(nameColor: .set(2), profileColor: .set(3), replyEmoji: .set(4), profileEmoji: .set(5),
            emojiStatus: .set(JerkgramLocalEmojiStatus(fileId: 6, expirationDate: nil))))
        let clear = try XCTUnwrap(override.updating(nameColor: .set(nil), profileColor: .set(nil), replyEmoji: .set(nil), profileEmoji: .set(nil),
            emojiStatus: .set(nil)))
        let stored = try XCTUnwrap(PreferencesEntry(clear)?.get(JerkgramLocalAppearanceSettings.self))
        for field in JerkgramLocalAppearanceSettings.ColorField.allCases {
            XCTAssertEqual(initial.mode(for: field), .inherit)
            XCTAssertEqual(override.mode(for: field), .override)
            XCTAssertEqual(stored.mode(for: field), .clear)
        }
        XCTAssertEqual(stored.emojiProjection, .clear)
        let inherited = try XCTUnwrap(stored.updating(nameColor: .inherit, replyEmoji: .inherit, emojiStatus: .inherit))
        XCTAssertEqual(inherited.mode(for: .name), .inherit)
        XCTAssertEqual(inherited.mode(for: .replyEmoji), .inherit)
        XCTAssertEqual(inherited.mode(for: .profile), .clear)
        XCTAssertEqual(inherited.mode(for: .profileEmoji), .clear)
        XCTAssertEqual(inherited.emojiProjection, .inherit)
        XCTAssertEqual(inherited.emojiFileId, 6)
    }

    func testProfileBackdropRequiresVisibleSurfaceAndAllowedMaterial() {
        var settings = JerkgramPrivacySettings()
        let enabled = JerkgramProfileBackdropPolicy(settings)
        let standard = JerkgramMaterialEnvironment(lowPower: false, reduceTransparency: false)
        let lowPower = JerkgramMaterialEnvironment(lowPower: true, reduceTransparency: false)
        let accessibility = JerkgramMaterialEnvironment(lowPower: true, reduceTransparency: true)
        XCTAssertTrue(enabled.materialIsAllowed(screenActive: true, environment: standard, nativeCover: false))
        XCTAssertTrue(enabled.materialIsAllowed(screenActive: true, environment: lowPower, nativeCover: false))
        XCTAssertFalse(enabled.materialIsAllowed(screenActive: true, environment: accessibility, nativeCover: false))
        XCTAssertFalse(enabled.materialIsAllowed(screenActive: true, environment: nil, nativeCover: false))
        XCTAssertFalse(enabled.materialIsAllowed(screenActive: false, environment: standard, nativeCover: false))
        XCTAssertFalse(enabled.materialIsAllowed(screenActive: true, environment: standard, nativeCover: true))
        settings[.mediaGlass] = false
        XCTAssertFalse(JerkgramProfileBackdropPolicy(settings).wantsAvatarMaterial)
        settings[.mediaGlass] = true
        settings[.profileAvatarBackdrop] = false
        XCTAssertFalse(JerkgramProfileBackdropPolicy(settings).wantsAvatarMaterial)
        XCTAssertFalse(JerkgramProfileBackdropPolicy(nil).wantsAvatarMaterial)
        XCTAssertTrue(JerkgramProfileDisplaySettings(nil, hidePhoneWhileInactive: true).hideOwnPhone)
    }

    func testProfileSettingsProjectOnlyEffectiveChangesAndRegistrationIsBounded() throws {
        var settings = JerkgramPrivacySettings()
        let defaults = JerkgramProfileDisplaySettings(settings)
        XCTAssertTrue(defaults.showIdentifiers)
        XCTAssertTrue(defaults.showDatacenter)
        XCTAssertTrue(defaults.showRegistration)
        XCTAssertFalse(defaults.hideOwnPhone)
        XCTAssertFalse(JerkgramProfileDisplaySettings(nil).showInformation)

        settings[.showProfileInformation] = false
        let disabled = JerkgramProfileDisplaySettings(settings)
        settings[.showProfileIdentifiers] = false
        settings[.readMessages] = true
        XCTAssertEqual(JerkgramProfileDisplaySettings(settings), disabled)
        settings[.hideOwnPhone] = true
        XCTAssertTrue(JerkgramProfileDisplaySettings(settings).hideOwnPhone)
        XCTAssertFalse(JerkgramProfileDisplaySettings(settings).showIdentifiers)

        let reported = JerkgramProfileMetadata.reportedMonth("07.2021", currentYear: 2026)
        XCTAssertEqual(reported?.month, 7)
        XCTAssertEqual(reported?.year, 2021)
        XCTAssertNil(JerkgramProfileMetadata.reportedMonth("13.2021", currentYear: 2026))
        XCTAssertNil(JerkgramProfileMetadata.reportedMonth("07.2027", currentYear: 2026))
        XCTAssertNil(JerkgramProfileMetadata.estimatedYears(peerId: 2_768_408))
        XCTAssertNil(JerkgramProfileMetadata.estimatedYears(peerId: 5_520_018_290))
        XCTAssertEqual(JerkgramProfileMetadata.estimatedYears(peerId: 1_974_255_900), 2021...2021)
        XCTAssertEqual(JerkgramProfileMetadata.estimatedYears(peerId: 155_000_000), 2015...2016)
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
        XCTAssertEqual(JerkgramDefaultFolderOrder.read(entry)?.ids, [8, 0, 7])
        let updated = JerkgramDefaultFolderOrder(ids: Array(0..<256))
        XCTAssertEqual(JerkgramDefaultFolderOrder.read(PreferencesEntry(updated)), updated)
    }

    func testDefaultFolderOrderRejectsCorruptEnvelopesBeforeDecoding() throws {
        struct OldOrder: Encodable { let ids: [Int32] }
        let oversized = try XCTUnwrap(PreferencesEntry(OldOrder(ids: Array(0..<257))))
        XCTAssertNil(JerkgramDefaultFolderOrder.read(oversized))
        let valid = try XCTUnwrap(PreferencesEntry(OldOrder(ids: [8, 0, 7])))
        XCTAssertNil(JerkgramDefaultFolderOrder.read(PreferencesEntry(data: Data(valid.data.dropLast()))))
        for (offset, badBytes) in [
            (7, [UInt8(0xff), 0xff, 0xff, 0x7f]), // Object length exceeds the backing data.
            (15, [0x05]), // "ids" has an object tag instead of Int32Array.
            (16, [0xff, 0xff, 0xff, 0x7f]), // Array count exceeds the backing data.
            (16, [0xff, 0xff, 0xff, 0xff]) // Negative array count.
        ] {
            var bytes = valid.data
            bytes.replaceSubrange(offset..<offset + badBytes.count, with: badBytes)
            XCTAssertNil(JerkgramDefaultFolderOrder.read(PreferencesEntry(data: bytes)))
        }
    }
}
