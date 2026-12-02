import Foundation
import UIKit
import AccountContext
import Display
import ItemListUI
import PeerNameColorScreen
import PresentationDataUtils
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData

public enum JerkgramSettingsPage: Hashable {
    case basic
    case ghostMode
    case messages
    case appearance
    case localPremium
    case dataAndBackup

    private var titleKey: JerkgramSettingsText {
        switch self {
        case .basic: return .basicFunctions
        case .ghostMode: return .ghostMode
        case .messages: return .messages
        case .appearance: return .appearance
        case .localPremium: return .localPremium
        case .dataAndBackup: return .dataAndBackup
        }
    }

    private var observedFlags: [JerkgramPrivacySetting] {
        switch self {
        case .basic: return [.showProfileInformation, .showProfileIdentifiers, .showProfileDatacenter, .showProfileRegistration]
        case .ghostMode: return [.readMessages, .typing, .recording, .uploading, .stickers, .games, .emoji, .online, .scheduledSend]
        case .messages: return [.archiveDeleted, .showArchivedDeleted, .archiveEdits, .showArchivedEdits, .portableReply, .blockedMessages, .blockedReactions]
        case .appearance: return [.mediaGlass, .profileAvatarBackdrop, .hideOwnPhone]
        case .localPremium: return [.localPremium, .enhancedTranslation, .savedTags, .onDeviceTranslation, .movableAllChats]
        case .dataAndBackup: return []
        }
    }

    fileprivate func privacyProjection(_ settings: JerkgramPrivacySettings?) -> JerkgramPrivacySettings? {
        guard let settings else { return nil }
        var result = JerkgramPrivacySettings()
        for flag in self.observedFlags {
            result[flag] = settings[flag]
        }
        if self == .localPremium {
            result.downloadBoost = settings.downloadBoost
        }
        return result
    }

    public func title(languageCode: String, inSettings: Bool = false) -> String {
        let key: JerkgramSettingsText = inSettings && self == .basic ? .settingsTitle : self.titleKey
        return key.title(russian: languageCode.lowercased().hasPrefix("ru"))
    }
}

private enum JerkgramSettingsAction: Equatable {
    case open(JerkgramSettingsPage)
    case privacy(JerkgramPrivacySetting)
    case sponsored
    case boost(JerkgramDownloadBoostMode)
    case balance(JerkgramVisualCurrency, JerkgramVisualBalances.Override?)
    case archiveHistory(JerkgramArchiveHistoryDuration)
    case archiveMedia(JerkgramArchiveMediaLimit)
    case botInbox
    case localProfileColors
    case localColorsEnabled(JerkgramLocalAppearanceSettings)
}

private struct JerkgramSettingsRow: ItemListNodeEntry {
    enum Content: Equatable {
        case header(String)
        case text(String)
        case toggle(String, Bool, enabled: Bool, JerkgramSettingsAction)
        case disclosure(String, String, icon: String?, enabled: Bool, JerkgramSettingsAction)
    }

    let section: ItemListSectionId
    let index: Int
    let content: Content

    var stableId: Int {
        return Int(self.section) * 100 + self.index
    }

    static func < (lhs: Self, rhs: Self) -> Bool {
        return lhs.stableId < rhs.stableId
    }

    func item(presentationData: ItemListPresentationData, arguments: Any) -> ListViewItem {
        let perform = arguments as! (JerkgramSettingsAction, Bool?) -> Void
        switch self.content {
        case let .header(title):
            return ItemListSectionHeaderItem(presentationData: presentationData, text: title, sectionId: self.section)
        case let .text(value):
            return ItemListTextItem(presentationData: presentationData, text: .plain(value), sectionId: self.section)
        case let .toggle(title, value, enabled, action):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: title, value: value,
                enableInteractiveChanges: false, enabled: enabled, sectionId: self.section, style: .blocks, updated: { value in
                    guard enabled else { return }
                    perform(action, value)
                })
        case let .disclosure(title, value, icon, enabled, action):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass,
                icon: icon.flatMap { UIImage(bundleImageName: $0) }, title: title, enabled: enabled, label: value,
                sectionId: self.section, style: .blocks, action: { perform(action, nil) })
        }
    }
}

private func jerkgramBoostTitle(_ mode: JerkgramDownloadBoostMode, russian: Bool) -> String {
    let text: JerkgramSettingsText
    switch mode {
    case .off: text = .downloadBoostOff
    case .medium: text = .downloadBoostMedium
    case .maximum: text = .downloadBoostMaximum
    }
    return text.title(russian: russian)
}

private func jerkgramHistoryTitle(_ duration: JerkgramArchiveHistoryDuration, russian: Bool) -> String {
    if duration == .disabled { return russian ? "Выкл." : "Off" }
    if let days = duration.days { return russian ? "\(days) дн." : "\(days) days" }
    return russian ? "Без срока" : "Forever"
}

private func jerkgramMediaTitle(_ limit: JerkgramArchiveMediaLimit, russian: Bool) -> String {
    if limit == .disabled { return russian ? "Выкл." : "Off" }
    if let bytes = limit.bytes { return "\(bytes / 1_048_576) MiB" }
    return russian ? "Без лимита" : "Unlimited"
}

private func jerkgramSettingsRows(page: JerkgramSettingsPage, privacy: JerkgramPrivacySettings?, sponsored: Bool,
                                 balances: JerkgramVisualBalances?, retention: JerkgramArchiveRetention.Policy?, appearance: JerkgramLocalAppearanceSettings?,
                                 isBot: Bool, russian: Bool) -> [JerkgramSettingsRow] {
    guard let privacy else { return [] }
    var rows: [JerkgramSettingsRow] = []

    func append(_ section: ItemListSectionId, _ index: Int, _ content: JerkgramSettingsRow.Content) {
        rows.append(JerkgramSettingsRow(section: section, index: index, content: content))
    }

    func text(_ key: JerkgramSettingsText) -> String {
        return key.title(russian: russian)
    }

    func switches(_ section: ItemListSectionId, _ title: JerkgramSettingsText, _ values: [(JerkgramPrivacySetting, JerkgramSettingsText)], enabled: Bool = true) {
        append(section, 0, .header(text(title)))
        for (index, (setting, label)) in values.enumerated() {
            append(section, index + 1, .toggle(text(label), privacy[setting], enabled: enabled, .privacy(setting)))
        }
    }

    switch page {
    case .basic:
        switches(0, .profileInformation, [
            (.showProfileInformation, .showProfileInformation), (.showProfileIdentifiers, .telegramId),
            (.showProfileDatacenter, .showDcs), (.showProfileRegistration, .registrationDate)
        ])
        append(1, 0, .header(text(.basicFunctions)))
        let stars = balances?.stars
        let gram = balances?.gram
        let local = russian ? "Локально" : "Local"
        let off = russian ? "Выключено" : "Off"
        let starsLabel = stars.map { "\($0.enabled ? local : off) · \($0.amount) ⭐" } ?? ""
        let gramLabel = gram.map { $0.enabled ? "\(local) · \($0.amount) GRAM" : (russian ? "Реальный баланс" : "Real balance") } ?? ""
        append(1, 50, .disclosure(text(.starsBalance), starsLabel, icon: nil, enabled: balances != nil, .balance(.stars, stars)))
        append(1, 51, .disclosure(text(.gramBalance), gramLabel, icon: "Item List/Icons/Gram", enabled: balances != nil, .balance(.gram, gram)))
        append(2, 0, .header(text(.backup)))
        append(2, 1, .disclosure(text(.dataAndBackup), "", icon: "Item List/Icons/Stories", enabled: true, .open(.dataAndBackup)))
        append(2, 2, .disclosure(text(.localPremium), "", icon: "Item List/Icons/Gram", enabled: true, .open(.localPremium)))
        if isBot {
            append(3, 0, .disclosure(text(.recoverBotInbox), "", icon: nil, enabled: true, .botInbox))
        }
    case .ghostMode:
        switches(0, .ghostMode, [
            (.readMessages, .readGhost), (.typing, .typing), (.recording, .recording), (.uploading, .uploading),
            (.stickers, .choosingSticker), (.games, .gameActivity), (.emoji, .choosingEmoji),
            (.online, .hideOnline), (.scheduledSend, .scheduledSend)
        ])
    case .messages:
        switches(0, .deletedMessages, [(.archiveDeleted, .saveDeletedMessages), (.showArchivedDeleted, .deletedMessages)])
        switches(1, .editHistory, [(.archiveEdits, .saveEditHistory), (.showArchivedEdits, .editHistory)])
        append(1, 3, .text(text(.savedDataHint)))
        switches(4, .deletedReplies, [(.portableReply, .portableReply)])
        append(4, 2, .text(text(.portableReplyHint)))
        switches(5, .blockedUsers, [(.blockedMessages, .hideBlockedMessages), (.blockedReactions, .hideBlockedReactions)])
    case .appearance:
        switches(0, .appearance, [(.mediaGlass, .mediaGlass)])
        append(0, 2, .toggle(text(.profileAvatarBackdrop), privacy[.profileAvatarBackdrop],
            enabled: privacy[.mediaGlass], .privacy(.profileAvatarBackdrop)))
        switches(1, .interface, [(.hideOwnPhone, .hideMyPhone)])
        append(1, 2, .text(text(.hidePhoneHint)))
    case .localPremium:
        switches(0, .localPremium, [(.localPremium, .unlockLocalPremium)])
        let enabled = privacy[.localPremium]
        if !isBot {
            append(1, 0, .header(text(.appearance)))
            if let appearance {
                append(1, 1, .toggle(text(.localColorsEnabled), appearance.colorsEnabled, enabled: enabled, .localColorsEnabled(appearance)))
            }
            append(1, 2, .disclosure(text(.localProfileColors), "", icon: nil, enabled: enabled, .localProfileColors))
        }
        append(2, 0, .header(text(.localPremiumMedia)))
        append(2, 1, .disclosure(text(.downloadBoost), jerkgramBoostTitle(privacy.downloadBoost, russian: russian),
            icon: nil, enabled: enabled, .boost(privacy.downloadBoost)))
        append(2, 2, .text(text(.downloadBoostHint)))
        // Sponsored visibility keeps its own existing opt-in and does not change server Premium.
        append(3, 0, .header(text(.messages)))
        append(3, 1, .toggle(text(.removeSponsored), sponsored, enabled: true, .sponsored))
        append(3, 2, .toggle(text(.enhancedTranslation), privacy[.enhancedTranslation], enabled: enabled, .privacy(.enhancedTranslation)))
        append(3, 3, .toggle(text(.localSavedTags), privacy[.savedTags], enabled: enabled, .privacy(.savedTags)))
        append(3, 4, .toggle(text(.onDeviceTranslation), privacy[.onDeviceTranslation], enabled: true, .privacy(.onDeviceTranslation)))
        append(3, 5, .toggle(text(.moveAllChats), privacy[.movableAllChats], enabled: true, .privacy(.movableAllChats)))
    case .dataAndBackup:
        if let retention {
            append(0, 0, .header(text(.retentionRules)))
            append(0, 1, .disclosure(text(.historyDuration), jerkgramHistoryTitle(retention.history, russian: russian),
                icon: nil, enabled: true, .archiveHistory(retention.history)))
            append(0, 2, .disclosure(text(.recoveredMediaLimit), jerkgramMediaTitle(retention.media, russian: russian),
                icon: nil, enabled: true, .archiveMedia(retention.media)))
        }
    }
    return rows
}

public func jerkgramSettingsController(context: AccountContext, page: JerkgramSettingsPage = .basic) -> ViewController {
    let account = context.account
    let recovery = page == .basic && account.isJerkgramBot ? MetaDisposable() : nil
    var recovering = false
    var push: ((ViewController) -> Void)?
    var present: ((ViewController) -> Void)?

    let perform: (JerkgramSettingsAction, Bool?) -> Void = { action, enabled in
        let presentation = context.sharedContext.currentPresentationData.with { $0 }
        let russian = presentation.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        func choose(title: String, labels: [(String, Bool, () -> Void)]) {
            let options = labels.map { title, selected, apply in
                TextAlertAction(type: selected ? .defaultAction : .genericAction, title: title, action: apply)
            }
            present?(textAlertController(context: context, title: title, text: "", actions: options, actionLayout: .vertical))
        }
        switch action {
        case let .open(page):
            push?(jerkgramSettingsController(context: context, page: page))
        case let .privacy(setting):
            if let enabled { let _ = account.setJerkgramPrivacy(setting, enabled: enabled).startStandalone() }
        case .sponsored:
            if let enabled { let _ = setJerkgramHideSponsoredContent(account: account, enabled: enabled).startStandalone() }
        case let .boost(selected):
            choose(title: JerkgramSettingsText.downloadBoost.title(russian: russian), labels: JerkgramDownloadBoostMode.allCases.map { mode in
                (jerkgramBoostTitle(mode, russian: russian), mode == selected, { let _ = account.setJerkgramDownloadBoost(mode).startStandalone() })
            })
        case let .balance(currency, stored):
            if let stored { push?(jerkgramVisualBalanceEditor(context: context, currency: currency, stored: stored)) }
        case let .archiveHistory(selected):
            choose(title: JerkgramSettingsText.historyDuration.title(russian: russian), labels: JerkgramArchiveHistoryDuration.allCases.map { value in
                (jerkgramHistoryTitle(value, russian: russian), value == selected, {
                    let _ = account.updateJerkgramArchiveRetention { $0.account.history = value }.startStandalone()
                })
            })
        case let .archiveMedia(selected):
            choose(title: JerkgramSettingsText.recoveredMediaLimit.title(russian: russian), labels: JerkgramArchiveMediaLimit.allCases.map { value in
                (jerkgramMediaTitle(value, russian: russian), value == selected, {
                    let _ = account.updateJerkgramArchiveRetention { $0.account.media = value }.startStandalone()
                })
            })
        case .localProfileColors:
            push?(UserAppearanceScreen(context: context, editingLocalColors: true))
        case let .localColorsEnabled(expected):
            guard let enabled else { return }
            let _ = (account.saveJerkgramLocalAppearance(expected: expected, colorsEnabled: enabled)
            |> deliverOnMainQueue).startStandalone(next: { saved in
                guard !saved else { return }
                let message = russian ? "Настройки внешности изменились. Повторите действие." : "Appearance settings changed. Try again."
                present?(textAlertController(context: context, title: nil, text: message,
                    actions: [TextAlertAction(type: .defaultAction, title: presentation.strings.Common_OK, action: {})]))
            })
        case .botInbox:
            guard let recovery, !recovering else { return }
            recovering = true
            let title = JerkgramSettingsText.recoverBotInbox.title(russian: russian)
            let done = TextAlertAction(type: .defaultAction, title: presentation.strings.Common_OK, action: {})
            recovery.set((account.recoverJerkgramBotInboxPage() |> deliverOnMainQueue).start(next: { result in
                let detail = result.finished
                    ? (russian ? "Восстановление завершено. Добавлено: \(result.inserted)." : "Recovery finished. Added: \(result.inserted).")
                    : (russian ? "Добавлено: \(result.inserted). Повторите действие для следующей страницы." : "Added: \(result.inserted). Select this option again for the next page.")
                present?(textAlertController(context: context, title: title, text: detail, actions: [done]))
            }, error: { _ in
                recovering = false
                let detail = russian ? "Telegram не предоставил эту страницу. Повторите попытку позже." : "Telegram did not provide this page. Try again later."
                present?(textAlertController(context: context, title: title, text: detail, actions: [done]))
            }, completed: {
                recovering = false
            }))
        }
    }

    let balances: Signal<JerkgramVisualBalances?, NoError> = page == .basic
        ? account.jerkgramVisualBalances |> map { Optional($0) } : .single(nil)
    let sponsored = page == .localPremium ? jerkgramHideSponsoredContent(account: account) : .single(false)
    let retention: Signal<JerkgramArchiveRetention.Policy?, NoError> = page == .dataAndBackup
        ? account.jerkgramAccountArchivePolicy : .single(nil)
    let privacy = account.jerkgramPrivacySettings
    |> map { page.privacyProjection($0) }
    |> distinctUntilChanged
    let appearance: Signal<JerkgramLocalAppearanceSettings?, NoError>
    if page == .localPremium && !account.isJerkgramBot {
        appearance = context.sharedContext.activeAccountContexts
        |> map { $0.primary?.account === account }
        |> distinctUntilChanged
        |> mapToSignal { active -> Signal<JerkgramLocalAppearanceSettings?, NoError> in
            return active ? account.jerkgramLocalAppearanceSettings : .single(nil)
        }
    } else {
        appearance = .single(nil)
    }
    let input = combineLatest(context.sharedContext.presentationData, privacy, sponsored, balances, retention, appearance)
    let state: Signal<(ItemListControllerState, (ItemListNodeState, Any)), NoError> = input
    |> deliverOnMainQueue
    |> map { presentation, privacy, sponsored, balances, retention, appearance in
        let language = presentation.strings.baseLanguageCode
        let presentationData = ItemListPresentationData(presentation)
        let rows = jerkgramSettingsRows(page: page, privacy: privacy, sponsored: sponsored, balances: balances,
            retention: retention, appearance: appearance, isBot: account.isJerkgramBot, russian: language.lowercased().hasPrefix("ru"))
        let controller = ItemListControllerState(presentationData: presentationData, title: .text(page.title(languageCode: language)),
            leftNavigationButton: nil, rightNavigationButton: nil, backNavigationButton: ItemListBackButton(title: presentation.strings.Common_Back), animateChanges: false)
        let list = ItemListNodeState(presentationData: presentationData, entries: rows, style: .blocks, animateChanges: false)
        return (controller, (list, perform as Any))
    }
    |> afterDisposed {
        recovery?.dispose()
    }

    let controller = ItemListController(context: context, state: state)
    push = { [weak controller] child in
        (controller?.navigationController as? NavigationController)?.pushViewController(child)
    }
    present = { [weak controller] child in
        guard let controller, controller.isNodeLoaded, controller.view.window != nil else { return }
        controller.present(child, in: .window(.root), with: nil)
    }
    return controller
}
