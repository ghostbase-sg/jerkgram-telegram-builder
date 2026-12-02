import Foundation
import Postbox
import SwiftSignalKit

final class JerkgramAccountPrivacy {
    private let state: Atomic<JerkgramPrivacyLifetime>
    private let changes: ValuePromise<JerkgramPrivacySettings?>
    private let sponsoredChanges: ValuePromise<Bool>
    private let publishQueue = Queue(name: "JerkgramAccountPrivacy")

    init(settings: JerkgramPrivacySettings, hidesSponsoredContent: Bool = false) {
        var state = JerkgramPrivacyLifetime(settings: settings)
        state.hidesSponsoredContent = hidesSponsoredContent
        self.state = Atomic(value: state)
        self.changes = ValuePromise(settings, ignoreRepeated: true)
        self.sponsoredChanges = ValuePromise(hidesSponsoredContent, ignoreRepeated: true)
    }

    // Main-queue state, allocated on first use and released with the account.
    var blockedPeersContext: BlockedPeersContext?

    var snapshot: JerkgramPrivacySettings? {
        return self.state.with { $0.snapshot }
    }

    var savedTagsRevision: UInt64 {
        return self.state.with { $0.savedTagsRevision }
    }

    var folderPolicy: (enabled: Bool, generation: UInt64) {
        return self.state.with { ($0.snapshot?[.movableAllChats] == true, $0.folderRevision) }
    }

    var translationPolicy: (JerkgramPrivacySettings?, UInt64) {
        return self.state.with { ($0.snapshot, $0.translationRevision) }
    }

    var signal: Signal<JerkgramPrivacySettings?, NoError> {
        return self.changes.get()
    }

    var hidesSponsoredContent: Bool {
        return self.state.with { $0.snapshot != nil && $0.hidesSponsoredContent }
    }

    var sponsoredSignal: Signal<Bool, NoError> {
        return self.sponsoredChanges.get()
    }

    func didCommitSponsoredVisibility(_ hidden: Bool) {
        _ = self.state.modify { state in
            var state = state
            if state.snapshot != nil { state.hidesSponsoredContent = hidden }
            return state
        }
        self.publishQueue.async { [weak self] in
            guard let self else { return }
            self.sponsoredChanges.set(self.hidesSponsoredContent)
        }
    }

    func didCommit(_ settings: JerkgramPrivacySettings) {
        _ = self.state.modify { state in
            var state = state
            _ = state.update(settings)
            return state
        }
        self.publishQueue.async { [weak self] in
            guard let self else { return }
            self.changes.set(self.snapshot)
        }
    }

    func close() {
        _ = self.state.modify { state in
            var state = state
            state.close()
            return state
        }
        self.publishQueue.async { [weak self] in
            self?.changes.set(nil)
            self?.sponsoredChanges.set(false)
        }
        Queue.mainQueue().async { [weak self] in
            self?.blockedPeersContext = nil
        }
    }
}

public extension Account {
    var jerkgramLocalSavedTagsEnabled: Bool {
        guard !self.supplementary, let settings = self.jerkgramPrivacy.snapshot else { return false }
        return settings[.localPremium] && settings[.savedTags]
    }

    var jerkgramSchedulesMessages: Bool {
        return !self.supplementary && self.jerkgramPrivacy.snapshot?[.scheduledSend] == true
    }

    var jerkgramSavedTagsRevision: UInt64 {
        return self.jerkgramPrivacy.savedTagsRevision
    }

    var jerkgramProfileDisplaySettings: JerkgramProfileDisplaySettings {
        return JerkgramProfileDisplaySettings(self.supplementary ? nil : self.jerkgramPrivacy.snapshot)
    }

    var jerkgramPrivacySettings: Signal<JerkgramPrivacySettings?, NoError> {
        return self.jerkgramPrivacy.signal
    }

    func closeJerkgramPrivacySession() {
        _ = self.jerkgramBotRecoveryId.swap(nil)
        self.jerkgramPrivacy.close()
    }

    func jerkgramBlockedPeersContext() -> BlockedPeersContext {
        assert(Queue.mainQueue().isCurrent())
        if let context = self.jerkgramPrivacy.blockedPeersContext {
            return context
        }
        let context = BlockedPeersContext(account: self, subject: .blocked)
        self.jerkgramPrivacy.blockedPeersContext = context
        return context
    }

    func setJerkgramPrivacy(_ setting: JerkgramPrivacySetting, enabled: Bool) -> Signal<Never, NoError> {
        return self.updateJerkgramAccountSettings { $0[setting] = enabled }
    }

    func setJerkgramDownloadBoost(_ mode: JerkgramDownloadBoostMode) -> Signal<Never, NoError> {
        return self.updateJerkgramAccountSettings { $0.downloadBoost = mode }
    }

    private func updateJerkgramAccountSettings(_ update: @escaping (inout JerkgramPrivacySettings) -> Void) -> Signal<Never, NoError> {
        guard !self.supplementary else { return .complete() }
        let privacy = self.jerkgramPrivacy
        let recordId = self.id
        let peerId = self.peerId
        let testing = self.testingEnvironment
        return self.postbox.transaction { transaction -> Void in
            guard privacy.snapshot != nil,
                  let state = transaction.getState() as? AuthorizedAccountState,
                  state.peerId == peerId,
                  state.isTestingEnvironment == testing else { return }
            var settings = JerkgramAccountPrivacy.read(transaction: transaction, recordId: recordId, peerId: peerId, testing: testing) ?? JerkgramPrivacySettings()
            let previous = settings
            update(&settings)
            guard settings != previous else { return }
            if settings.usesArchive && !previous.usesArchive {
                JerkgramArchivePostbox.bootstrapLegacyRetention(transaction, owner: peerId, testing: testing, supplementary: false)
            }
            let committed = settings
            JerkgramAccountPrivacy.write(transaction: transaction, recordId: recordId, peerId: peerId, testing: testing, settings: settings)
            transaction.afterCommit { [weak owner = privacy] in owner?.didCommit(committed) }
        }
        |> ignoreValues
    }
}

public extension UnauthorizedAccount {
    var jerkgramSafeLogin: Signal<Bool, NoError> {
        let testing = self.testingEnvironment
        let recordId = self.id.int64
        let key = JerkgramPreAuthorizationPrivacy.key
        return self.postbox.preferencesView(keys: [key])
        |> map { view in
            guard let entry = view.values[key]?.get(JerkgramPreAuthorizationPrivacy.self),
                  entry.recordId == recordId, entry.testing == testing else { return true }
            return entry.safeLogin
        }
        |> distinctUntilChanged
    }

    func prepareJerkgramSafeLogin() -> Signal<Never, NoError> {
        return self.writeJerkgramSafeLogin(enabled: true, onlyIfMissing: true)
    }

    func setJerkgramSafeLogin(enabled: Bool) -> Signal<Never, NoError> {
        return self.writeJerkgramSafeLogin(enabled: enabled, onlyIfMissing: false)
    }

    private func writeJerkgramSafeLogin(enabled: Bool, onlyIfMissing: Bool) -> Signal<Never, NoError> {
        let testing = self.testingEnvironment
        let recordId = self.id.int64
        let key = JerkgramPreAuthorizationPrivacy.key
        return self.postbox.transaction { transaction -> Void in
            if let state = transaction.getState() {
                guard let state = state as? UnauthorizedAccountState,
                      state.isTestingEnvironment == testing else { return }
            }
            if onlyIfMissing,
               let entry = transaction.getPreferencesEntry(key: key)?.get(JerkgramPreAuthorizationPrivacy.self),
               entry.recordId == recordId, entry.testing == testing { return }
            transaction.updatePreferencesEntry(key: key, { _ in
                PreferencesEntry(JerkgramPreAuthorizationPrivacy(recordId: recordId, safeLogin: enabled, testing: testing))
            })
        }
        |> ignoreValues
    }
}
