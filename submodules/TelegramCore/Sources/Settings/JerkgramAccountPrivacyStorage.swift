import Foundation
import Postbox

struct StoredJerkgramPrivacy: Codable {
    let recordId: Int64
    let peerId: Int64
    let testing: Bool
    let settings: JerkgramPrivacySettings
    let archivePreferencesMigrated: Bool?
    let productPreferencesMigrated: Bool?
    let mediaSettingsMigrated: Bool?
    var profilePreferencesMigrated: Bool? = nil
    var profileBackdropMigrated: Bool? = nil
}

struct JerkgramPreAuthorizationPrivacy: Codable {
    static let key = applicationSpecificPreferencesKey(0x4a49)
    let recordId: Int64
    let safeLogin: Bool
    let testing: Bool
}

extension JerkgramAccountPrivacy {
    // The owning Account and its Postbox supply record identity. Peer and
    // environment are verified before writing, including on a late callback.
    static let key = applicationSpecificPreferencesKey(0x4a48)

    private static func stored(transaction: Transaction, recordId: AccountRecordId, peerId: PeerId, testing: Bool) -> StoredJerkgramPrivacy? {
        guard let entry = transaction.getPreferencesEntry(key: self.key)?.get(StoredJerkgramPrivacy.self),
              entry.recordId == recordId.int64, entry.peerId == peerId.toInt64(), entry.testing == testing else { return nil }
        return entry
    }

    static func read(transaction: Transaction, recordId: AccountRecordId, peerId: PeerId, testing: Bool) -> JerkgramPrivacySettings? {
        return self.stored(transaction: transaction, recordId: recordId, peerId: peerId, testing: testing)?.settings
    }

    static func write(transaction: Transaction, recordId: AccountRecordId, peerId: PeerId, testing: Bool, settings: JerkgramPrivacySettings) {
        let entry = StoredJerkgramPrivacy(recordId: recordId.int64, peerId: peerId.toInt64(), testing: testing, settings: settings, archivePreferencesMigrated: true, productPreferencesMigrated: true, mediaSettingsMigrated: true, profilePreferencesMigrated: true, profileBackdropMigrated: true)
        transaction.updatePreferencesEntry(key: self.key, { _ in PreferencesEntry(entry) })
    }

    private static func importMediaSettings(into settings: inout JerkgramPrivacySettings, peerId: PeerId, testing: Bool, legacyDefaults: UserDefaults) {
        guard !testing else { return }
        let key = "jerkgram.account.\(peerId.toInt64()).setting.jerkgram.DownloadBoost.Mode"
        let glassKey = "jerkgram.account.\(peerId.toInt64()).setting.jerkgram.Glass.Enabled"
        if let enabled = legacyDefaults.object(forKey: glassKey) as? Bool {
            settings[.mediaGlass] = enabled
        }
        if let value = legacyDefaults.string(forKey: key), let mode = JerkgramDownloadBoostMode(rawValue: value) {
            settings.downloadBoost = mode
        }
    }

    static func bootstrap(transaction: Transaction, recordId: AccountRecordId, peerId: PeerId, testing: Bool, supplementary: Bool, legacyDefaults: UserDefaults = .standard) -> JerkgramPrivacySettings {
        let pending = transaction.getPreferencesEntry(key: JerkgramPreAuthorizationPrivacy.key)?.get(JerkgramPreAuthorizationPrivacy.self)
        let safeLogin = pending.flatMap { intent in
            intent.recordId == recordId.int64 && intent.testing == testing ? intent.safeLogin : nil
        }
        if let entry = self.stored(transaction: transaction, recordId: recordId, peerId: peerId, testing: testing) {
            var settings = entry.settings
            var migrated = false
            if !supplementary, entry.archivePreferencesMigrated != true || entry.productPreferencesMigrated != true || entry.mediaSettingsMigrated != true || entry.profilePreferencesMigrated != true || entry.profileBackdropMigrated != true {
                let readLegacy: (String) -> Bool? = { legacyDefaults.object(forKey: $0) as? Bool }
                if entry.archivePreferencesMigrated != true {
                    settings.importLegacyArchive(peerId: peerId.toInt64(), isTesting: testing, readLegacy: readLegacy)
                }
                if entry.productPreferencesMigrated != true {
                    settings.importLegacyProductSettings(peerId: peerId.toInt64(), isTesting: testing, readLegacy: readLegacy)
                }
                if entry.mediaSettingsMigrated != true {
                    self.importMediaSettings(into: &settings, peerId: peerId, testing: testing, legacyDefaults: legacyDefaults)
                }
                if entry.profilePreferencesMigrated != true {
                    settings.importLegacyProfile(peerId: peerId.toInt64(), isTesting: testing, readLegacy: readLegacy)
                }
                if entry.profileBackdropMigrated != true {
                    settings.importLegacyProfileBackdrop(peerId: peerId.toInt64(), isTesting: testing, readLegacy: readLegacy)
                }
                migrated = true
            }
            if let safeLogin {
                settings.applySafeLogin(enabled: safeLogin)
                migrated = true
                if !supplementary {
                    transaction.updatePreferencesEntry(key: JerkgramPreAuthorizationPrivacy.key, { _ in nil })
                }
            }
            if migrated && !supplementary {
                self.write(transaction: transaction, recordId: recordId, peerId: peerId, testing: testing, settings: settings)
            }
            return settings
        }
        var settings = JerkgramPrivacySettings.migrated(peerId: peerId.toInt64(), isTesting: testing, safeLogin: safeLogin) { key in
            return legacyDefaults.object(forKey: key) as? Bool
        }
        if !supplementary {
            self.importMediaSettings(into: &settings, peerId: peerId, testing: testing, legacyDefaults: legacyDefaults)
            self.write(transaction: transaction, recordId: recordId, peerId: peerId, testing: testing, settings: settings)
            transaction.updatePreferencesEntry(key: JerkgramPreAuthorizationPrivacy.key, { _ in nil })
        }
        return settings
    }
}
