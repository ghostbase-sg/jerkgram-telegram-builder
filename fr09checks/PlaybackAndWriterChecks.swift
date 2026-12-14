import Foundation
import Camera
import SwiftSignalKit

@main
struct PlaybackAndWriterChecks {
    private static func checkLegacyClaim() {
        let suite = "JGLegacyTests." + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        let owner = "jerkgram.Settings.LegacyVisualTextOwner.V1"
        let account: Int64 = 8_000_000_123
        let first = "jerkgram.account.\(account).setting."
        let second = "jerkgram.account.9.setting."
        let ram = "jerkgram.Appearance.ShowRamUnderClock"
        let style = "jerkgram.Messages.SendTextStyle"
        let animated = "jerkgram.ProfileBlur.Animated"
        let phone = "jerkgram.Appearance.HideOwnPhone"
        let messages = "jerkgram.Messages.HideBlockedMessages"
        let reactions = "jerkgram.Messages.HideBlockedReactions"
        JerkgramPreferenceMigration.activate(accountId: account, defaults: defaults)
        precondition(defaults.object(forKey: owner) == nil)
        defaults.removePersistentDomain(forName: suite)
        defaults.set(true, forKey: ram)
        defaults.set("italic", forKey: style)
        defaults.set(true, forKey: animated)
        defaults.set(true, forKey: messages)
        defaults.set(true, forKey: reactions)
        defaults.set(false, forKey: first + reactions)
        defaults.set(true, forKey: phone)
        JerkgramPreferenceMigration.activate(accountId: account, defaults: defaults)
        precondition((defaults.object(forKey: owner) as? NSNumber)?.int64Value == account)
        precondition(defaults.bool(forKey: first + phone))
        precondition(defaults.bool(forKey: first + messages) && !defaults.bool(forKey: first + reactions))
        defaults.removeObject(forKey: "jerkgram.Settings.OwnPhoneMigration.V1")
        defaults.set(false, forKey: first + phone)
        // Recreate an interrupted import with RAM already scoped. Restart on
        // another account first, then resume without undoing a local edit.
        defaults.removeObject(forKey: "jerkgram.Settings.VisualTextMigration.V2")
        defaults.removeObject(forKey: "jerkgram.Settings.RAMMigration.V1")
        defaults.removeObject(forKey: first + style)
        defaults.removeObject(forKey: first + animated)
        defaults.set(false, forKey: first + ram)
        JerkgramPreferenceMigration.activate(accountId: 9, defaults: defaults)
        for key in [ram, style, animated, phone, messages, reactions] {
            precondition(defaults.object(forKey: second + key) == nil)
        }
        JerkgramPreferenceMigration.activate(accountId: account, defaults: defaults)
        precondition(defaults.string(forKey: first + style) == "italic")
        precondition(defaults.bool(forKey: first + animated))
        let styleOwner = JerkgramGlassPreference(accountPeerId: account, defaults: defaults)
        precondition(styleOwner.currentSelection[.animated])
        styleOwner.setEnabled(true)
        styleOwner.setEnabled(false)
        precondition(styleOwner.currentSelection[.animated] && !styleOwner.current)
        let otherOwner = JerkgramGlassPreference(accountPeerId: 9, defaults: defaults)
        precondition(!otherOwner.currentSelection[.animated])
        styleOwner.set(.animated, enabled: false)
        styleOwner.setEnabled(true)
        precondition(!JerkgramGlassPreference(accountPeerId: account, defaults: defaults).currentSelection[.animated])
        precondition(defaults.object(forKey: first + phone) as? Bool == false)
        precondition(defaults.object(forKey: first + ram) as? Bool == false)
    }

    private final class RefusingDefaults: UserDefaults {
        var rejected: String?
        override func set(_ value: Bool, forKey key: String) {
            if key != self.rejected { super.set(value, forKey: key) }
        }
        override func set(_ value: Any?, forKey key: String) {
            if key != self.rejected { super.set(value, forKey: key) }
        }
    }

    private static func checkInterruptedCopy() {
        let suite = UUID().uuidString
        let store = RefusingDefaults(suiteName: suite)!
        defer { store.removePersistentDomain(forName: suite) }
        let key = "jerkgram.Appearance.MessageSeconds"
        let scoped = "jerkgram.account.11.setting." + key
        store.set(false, forKey: key)
        store.rejected = "jerkgram.Settings.LegacyVisualTextOwner.V1"
        JerkgramPreferenceMigration.activate(accountId: 11, defaults: store)
        precondition(store.object(forKey: scoped) == nil)
        store.rejected = scoped
        JerkgramPreferenceMigration.activate(accountId: 11, defaults: store)
        precondition(store.object(forKey: "jerkgram.Settings.VisualTextMigration.V2") == nil)
        store.rejected = nil
        JerkgramPreferenceMigration.activate(accountId: 12, defaults: store)
        precondition(store.object(forKey: "jerkgram.account.12.setting." + key) == nil)
        JerkgramPreferenceMigration.activate(accountId: 11, defaults: store)
        precondition(store.object(forKey: scoped) as? Bool == false)
        precondition(store.bool(forKey: "jerkgram.Settings.VisualTextMigration.V2"))
    }

    static func main() {
        checkInterruptedCopy()
        checkLegacyClaim()
        let suite = "JGGlassTests." + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        let a = JerkgramGlassPreference(accountPeerId: 1, defaults: defaults)
        precondition(!a.current)
        let fresh = JerkgramGlassPreference(accountPeerId: 3, defaults: defaults)
        fresh.setEnabled(true)
        var freshSelection: JerkgramGlassPreference.Selection?
        let freshToken = fresh.selections.start(next: { freshSelection = $0 })
        for option in JerkgramGlassPreference.Option.allCases {
            precondition(freshSelection?[option] == false)
        }
        freshToken.dispose()
        var received: [Bool] = []
        let token = a.changes.start(next: {
            precondition(a.current == $0)
            received.append($0)
        })
        defaults.set(false, forKey: "jerkgram.Glass.Enabled")
        defaults.set("unrecognized", forKey: "jerkgram.Messages.SendTextStyle")
        defaults.set(false, forKey: "jerkgram.ProfileBlur.Avatar")
        defaults.set(true, forKey: "jerkgram.ProfileBlur.Tint")
        defaults.set(true, forKey: "jerkgram.Settings.Translucency") // never had legacy fallback
        defaults.set(true, forKey: "jerkgram.Appearance.MessageSeconds")
        defaults.set(false, forKey: "jerkgram.account.1.setting.jerkgram.Appearance.MessageSeconds")
        defaults.set(true, forKey: "jerkgram.account.1.setting.jerkgram.ProfileBlur.Avatar")
        JerkgramPreferenceMigration.activate(accountId: 1, defaults: defaults)
        JerkgramPreferenceMigration.activate(accountId: 2, defaults: defaults)
        precondition(defaults.bool(forKey: "jerkgram.account.1.setting.jerkgram.ProfileBlur.Avatar"))
        precondition(defaults.string(forKey: "jerkgram.account.1.setting.jerkgram.Messages.SendTextStyle") == "unrecognized")
        precondition(defaults.object(forKey: "jerkgram.account.2.setting.jerkgram.Messages.SendTextStyle") == nil)
        precondition(defaults.object(forKey: "jerkgram.account.1.setting.jerkgram.Appearance.MessageSeconds") as? Bool == false)
        precondition(defaults.object(forKey: "jerkgram.account.2.setting.jerkgram.Appearance.MessageSeconds") == nil)
        a.refresh()
        precondition(!a.current)
        a.setEnabled(true)
        a.setEnabled(false)
        a.setEnabled(false)
        let b = JerkgramGlassPreference(accountPeerId: 2, defaults: defaults)
        precondition(!b.current && !JerkgramGlassPreference(accountPeerId: 1, defaults: defaults).current)
        defaults.set(true, forKey: "jerkgram.account.1.setting.jerkgram.Glass.Enabled")
        a.setEnabled(true)
        token.dispose()
        a.setEnabled(false)
        precondition(received == [false, true, false, true])
        precondition(!defaults.bool(forKey: "jerkgram.Glass.Enabled"))
        var styles: [JerkgramGlassPreference.Style?] = []
        var switches: [Bool] = []
        let styleToken = a.styles.start(next: { styles.append($0) })
        let switchToken = a.changes.start(next: { switches.append($0) })
        var edits: [JerkgramGlassPreference.Selection] = []
        let editToken = a.editingValues.start(next: { edits.append($0) })
        precondition(edits.count == 1 && !edits[0].enabled && edits[0][.tint])
        a.set(.tint, enabled: false)
        a.set(.tint, enabled: false)
        precondition(edits.count == 2 && !edits[1][.tint])
        let offline = JerkgramGlassPreference(accountPeerId: 1, defaults: defaults)
        let offlineToken = offline.editingValues.start(next: { value in
            precondition(!value.enabled && !value[.tint] && value[.avatar])
        })
        offlineToken.dispose()
        a.set(.tint, enabled: true)
        editToken.dispose()
        precondition(styles.count == 1 && styles[0] == nil)
        a.setEnabled(true)
        precondition(styles[1]?.avatar == true && styles[1]?.tint == true && styles[1]?.reduced == false)
        a.set(.tint, enabled: false)
        a.set(.tint, enabled: false)
        // The Build203 playlist listens only to the master switch.
        a.set(.reduced, enabled: true)
        a.refresh()
        let reopened = JerkgramGlassPreference(accountPeerId: 1, defaults: defaults)
        precondition(reopened.current && reopened.currentSelection[.reduced])
        precondition(switches == [false, true])
        precondition(styles.count == 4 && switches == [false, true])
        a.setEnabled(false)
        a.setEnabled(true)
        precondition(styles.count == 6 && styles[5] == styles[3])
        precondition(styles[5]?.tint == false && styles[5]?.reduced == true)
        precondition(switches == [false, true, false, true])
        precondition(defaults.object(forKey: "jerkgram.account.2.setting.jerkgram.ProfileBlur.Tint") == nil)
        var settings: [JerkgramGlassPreference.Style?] = []
        let settingsToken = a.settingsStyles.start(next: { settings.append($0) })
        precondition(settings.count == 1 && settings[0] == nil)
        a.set(.settings, enabled: true)
        precondition(settings.count == 2 && settings[1] == styles[5] && styles.count == 6)
        precondition(defaults.bool(forKey: "jerkgram.account.1.setting.jerkgram.Settings.Translucency"))
        precondition(!defaults.bool(forKey: "jerkgram.account.2.setting.jerkgram.Settings.Translucency"))
        a.setEnabled(false)
        precondition(a.currentSelection[.settings] && !a.current)
        let restored = JerkgramGlassPreference(accountPeerId: 1, defaults: defaults)
        precondition(!restored.current)
        restored.setEnabled(true)
        let restoreToken = restored.settingsStyles.start(next: { precondition($0 == styles[5]) })
        restoreToken.dispose()
        a.refresh()
        precondition(settings.count == 4 && settings[2] == nil && settings[3] == settings[1])
        a.set(.settings, enabled: false)
        a.set(.avatar, enabled: false)
        precondition(settings.count == 5 && settings[4] == nil)
        settingsToken.dispose()
        styleToken.dispose()
        switchToken.dispose()
        defaults.removePersistentDomain(forName: suite)
        let ram = "jerkgram.Appearance.ShowRamUnderClock"
        let firstRAM = "jerkgram.account.1.setting." + ram
        let secondRAM = "jerkgram.account.2.setting." + ram
        defaults.set(true, forKey: "jerkgram.Settings.VisualTextMigration.V2")
        defaults.set(true, forKey: ram)
        JerkgramPreferenceMigration.activate(accountId: 1, defaults: defaults)
        JerkgramPreferenceMigration.activate(accountId: 2, defaults: defaults)
        precondition(defaults.bool(forKey: firstRAM) && defaults.object(forKey: secondRAM) == nil)
        defaults.set(false, forKey: firstRAM)
        JerkgramPreferenceMigration.activate(accountId: 1, defaults: defaults)
        precondition(!defaults.bool(forKey: firstRAM) && defaults.bool(forKey: ram))
        defaults.removePersistentDomain(forName: suite)
        defaults.set(1, forKey: "jerkgram.Settings.ActiveProjectionAccount.V176")
        defaults.set(true, forKey: ram)
        defaults.set(false, forKey: firstRAM)
        defaults.set(true, forKey: "jerkgram.Glass.Enabled")
        defaults.set(true, forKey: "jerkgram.account.1.setting.jerkgram.Glass.Enabled")
        defaults.set(true, forKey: "jerkgram.account.1.setting.jerkgram.Settings.Translucency")
        JerkgramPreferenceMigration.activate(accountId: 2, defaults: defaults)
        JerkgramPreferenceMigration.activate(accountId: 1, defaults: defaults)
        precondition(defaults.object(forKey: ram) as? Bool == true)
        precondition(!JerkgramGlassPreference(accountPeerId: 2, defaults: defaults).current)
        precondition(defaults.object(forKey: secondRAM) == nil)
        precondition(defaults.object(forKey: firstRAM) as? Bool == false)
        let upgraded = JerkgramGlassPreference(accountPeerId: 1, defaults: defaults)
        let upgradedToken = upgraded.settingsStyles.start(next: { precondition($0 != nil) })
        upgradedToken.dispose()
        print("PASS profile preference restore, isolation, equality and disposal")

        for (rate, channels) in [(8000.0, 1), (16000, 1), (48000, 1), (96000, 2), (96000, 6), (Double.nan, 0)] {
            let format = CameraAudioWriterFormat(inputSampleRate: rate, inputChannelCount: channels)
            let first = CameraAudioEncoding(format: format, bitRate: 64000)
            precondition(first.startupRetries(hasBluetoothHFPInput: false).isEmpty)
            let retries = first.startupRetries(hasBluetoothHFPInput: true)
            precondition(retries.count == (format == .fallback ? 1 : 2))
            precondition(!retries.contains(first))
            precondition(retries.allSatisfy { $0.format?.channelCount == 1 && $0.format?.isInputFormat == false })
            precondition(retries[0].format?.sampleRate == format.sampleRate && retries[0].bitRate == 32000)
            if retries.count == 2 {
                precondition(retries[1] == CameraAudioEncoding(format: .fallback, bitRate: 64000))
            }
        }
        let unspecified = CameraAudioEncoding(format: nil, bitRate: 64000)
        precondition(unspecified.startupRetries(hasBluetoothHFPInput: true).first?.format == .fallback)
        print("PASS HFP bounded startup candidates and no retry on other routes")
    }
}
