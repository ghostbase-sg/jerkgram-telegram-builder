import Foundation
import Postbox
import SwiftSignalKit

private let jerkgramLocalAppearanceKey: ValueBoxKey = {
    let key = ValueBoxKey(length: 4)
    key.setInt32(0, value: 0x4A470004)
    return key
}()

public extension JerkgramLocalEmojiStatus {
    var peerEmojiStatus: PeerEmojiStatus {
        return PeerEmojiStatus(content: .emoji(fileId: self.fileId), expirationDate: self.expirationDate)
    }

    func whileCurrent() -> Signal<JerkgramLocalEmojiStatus?, NoError> {
        return deferred {
            let now = Date().timeIntervalSince1970
            guard self.isActive(at: now) else { return .single(nil) }
            let current: Signal<JerkgramLocalEmojiStatus?, NoError> = .single(self)
            guard let expirationDate = self.expirationDate else { return current }
            let expired: Signal<JerkgramLocalEmojiStatus?, NoError> = .single(nil)
            return current |> then(expired |> delay(Double(expirationDate) - now, queue: .mainQueue()))
        }
    }
}

public extension JerkgramLocalEmojiProjection {
    func projectedStatus(_ server: PeerEmojiStatus?) -> PeerEmojiStatus? {
        switch self {
        case .inherit: return server
        case .clear: return nil
        case let .status(status): return status.peerEmojiStatus
        }
    }

    var whileCurrent: Signal<JerkgramLocalEmojiProjection, NoError> {
        guard case let .status(status) = self else { return .single(self) }
        return status.whileCurrent()
        |> map { $0.map(JerkgramLocalEmojiProjection.status) ?? .inherit }
    }
}

public extension JerkgramLocalAppearanceSettings {
    /// Call only from a consumer for its own account's display peer.
    func projectedProfilePeer(_ peer: EnginePeer, emoji: JerkgramLocalEmojiProjection = .inherit, previewColors: Bool = false) -> EnginePeer {
        guard case let .user(user) = peer, user.botInfo == nil, user.id.toInt64() == self.peer else { return peer }
        var projected = user
        if self.colorsEnabled || previewColors {
            if self.overrides(.name) {
                let nameColor = self.nameColor.map { PeerColor.preset(PeerNameColor(rawValue: $0)) }
                if projected.nameColor != nameColor { projected = projected.withUpdatedNameColor(nameColor) }
            }
            if self.overrides(.profile) {
                let profileColor = self.profileColor.map(PeerNameColor.init(rawValue:))
                if projected.profileColor != profileColor { projected = projected.withUpdatedProfileColor(profileColor) }
            }
            if self.overrides(.replyEmoji) && projected.backgroundEmojiId != self.replyEmoji {
                projected = projected.withUpdatedBackgroundEmojiId(self.replyEmoji)
            }
            if self.overrides(.profileEmoji) && projected.profileBackgroundEmojiId != self.profileEmoji {
                projected = projected.withUpdatedProfileBackgroundEmojiId(self.profileEmoji)
            }
        }
        let status = emoji.projectedStatus(projected.emojiStatus)
        if projected.emojiStatus != status {
            projected = projected.withUpdatedEmojiStatus(status)
        }
        return .user(projected)
    }
}

public extension Account {
    /// The caller owns the subscription and decides when its surface is active.
    var jerkgramLocalAppearanceSettings: Signal<JerkgramLocalAppearanceSettings?, NoError> {
        guard !self.supplementary, !self.isJerkgramBot else { return .single(nil) }
        let defaults = JerkgramLocalAppearanceSettings(owner: self.id.int64, peer: self.peerId.toInt64(), testing: self.testingEnvironment)
        return self.jerkgramPrivacySettings
        |> map { $0?[.localPremium] == true }
        |> distinctUntilChanged
        |> mapToSignal { enabled -> Signal<JerkgramLocalAppearanceSettings?, NoError> in
            guard enabled else { return .single(nil) }
            return self.postbox.preferencesView(keys: [jerkgramLocalAppearanceKey])
            |> map { view -> JerkgramLocalAppearanceSettings? in
                guard let entry = view.values[jerkgramLocalAppearanceKey] else { return defaults }
                guard let settings = entry.get(JerkgramLocalAppearanceSettings.self),
                      settings.belongsTo(owner: defaults.owner, peer: defaults.peer, testing: defaults.testing) else { return nil }
                return settings
            }
        }
        |> distinctUntilChanged
    }

    var jerkgramLocalEmojiProjection: Signal<JerkgramLocalEmojiProjection, NoError> {
        return self.jerkgramLocalAppearanceSettings
        |> map { $0?.emojiProjection ?? .inherit }
        |> distinctUntilChanged
    }

    func saveJerkgramLocalAppearance(expected: JerkgramLocalAppearanceSettings, colorsEnabled: Bool? = nil,
                                    nameColor: JerkgramAppearanceEdit<Int32> = .unchanged,
                                    profileColor: JerkgramAppearanceEdit<Int32> = .unchanged,
                                    replyEmoji: JerkgramAppearanceEdit<Int64> = .unchanged,
                                    profileEmoji: JerkgramAppearanceEdit<Int64> = .unchanged,
                                    emojiStatus: JerkgramAppearanceEdit<JerkgramLocalEmojiStatus> = .unchanged) -> Signal<Bool, NoError> {
        guard !self.supplementary, !self.isJerkgramBot else { return .single(false) }
        let recordId = self.id
        let peerId = self.peerId
        let testing = self.testingEnvironment
        let privacy = self.jerkgramPrivacy
        return self.postbox.transaction { transaction -> Bool in
            guard privacy.snapshot != nil,
                  let state = transaction.getState() as? AuthorizedAccountState, state.peerId == peerId,
                  state.isTestingEnvironment == testing,
                  JerkgramAccountPrivacy.read(transaction: transaction, recordId: recordId, peerId: peerId, testing: testing)?[.localPremium] == true,
                  let user = transaction.getPeer(peerId) as? TelegramUser, user.botInfo == nil,
                  expected.belongsTo(owner: recordId.int64, peer: peerId.toInt64(), testing: testing) else { return false }
            let stored: JerkgramLocalAppearanceSettings
            if let entry = transaction.getPreferencesEntry(key: jerkgramLocalAppearanceKey) {
                guard let value = entry.get(JerkgramLocalAppearanceSettings.self) else { return false }
                stored = value
            } else {
                stored = JerkgramLocalAppearanceSettings(owner: recordId.int64, peer: peerId.toInt64(), testing: testing)
            }
            guard stored == expected,
                  let updated = stored.updating(colorsEnabled: colorsEnabled, nameColor: nameColor, profileColor: profileColor,
                      replyEmoji: replyEmoji, profileEmoji: profileEmoji, emojiStatus: emojiStatus) else { return false }
            guard stored != updated else { return true }
            transaction.updatePreferencesEntry(key: jerkgramLocalAppearanceKey, { _ in PreferencesEntry(updated) })
            return true
        }
    }
}
