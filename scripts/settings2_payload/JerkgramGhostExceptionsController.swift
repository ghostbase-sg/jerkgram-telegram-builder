import Foundation
import UIKit
import AsyncDisplayKit
import Display
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData
import TelegramUIPreferences
import ItemListUI
import ItemListPeerItem
import ItemListPeerActionItem
import PresentationDataUtils
import AccountContext

private let ghostExceptionFlags: [JerkgramGhostFlag] = [
    .readMessages, .typingActions, .recordingActions, .uploadingActions,
    .stickerActivity, .gameActivity, .emojiActivity
]

private func ghostExceptionTitle(_ flag: JerkgramGhostFlag, russian: Bool) -> String {
    switch flag {
    case .readMessages: return russian ? "Прочтение сообщений" : "Read receipts"
    case .typingActions: return russian ? "Набор текста" : "Typing"
    case .recordingActions: return russian ? "Запись голоса и видео" : "Voice and video recording"
    case .uploadingActions: return russian ? "Загрузка медиа и файлов" : "Media and file uploads"
    case .stickerActivity: return russian ? "Выбор стикеров" : "Choosing stickers"
    case .gameActivity: return russian ? "Игра" : "Playing games"
    case .emojiActivity: return russian ? "Действия с эмодзи" : "Emoji interactions"
    case .presence, .scheduledSend: return ""
    }
}

private func ghostExceptionValue(_ value: JerkgramGhostPeerOverride, russian: Bool) -> String {
    switch value {
    case .inherit: return russian ? "По общей настройке" : "Use account setting"
    case .suppress: return russian ? "Скрывать" : "Hide"
    case .allow: return russian ? "Показывать" : "Show"
    }
}

private struct GhostExceptionsState: Equatable {
    var peerIds: Set<Int64>
    var expanded: Set<Int64> = []
    var editing = false
    var revealed: Int64?
    var overrides: [Int64: [JerkgramGhostFlag: JerkgramGhostPeerOverride]]
}

private final class GhostExceptionsArguments {
    let context: AccountContext
    let add: () -> Void
    let open: (EnginePeer) -> Void
    let expand: (Int64) -> Void
    let remove: (Int64) -> Void
    let reveal: (EnginePeer.Id?, EnginePeer.Id?) -> Void
    let choose: (Int64, JerkgramGhostFlag) -> Void

    init(context: AccountContext, add: @escaping () -> Void, open: @escaping (EnginePeer) -> Void,
         expand: @escaping (Int64) -> Void, remove: @escaping (Int64) -> Void,
         reveal: @escaping (EnginePeer.Id?, EnginePeer.Id?) -> Void,
         choose: @escaping (Int64, JerkgramGhostFlag) -> Void) {
        self.context = context
        self.add = add
        self.open = open
        self.expand = expand
        self.remove = remove
        self.reveal = reveal
        self.choose = choose
    }
}

// The underlying Telegram peer item owns avatar/name layout, separators, swipe
// deletion and profile selection. Only its trailing arrow gets an independent
// 44-point control. No shared ItemListPeerItem implementation is modified.
private final class GhostDisclosureButton: UIButton {
    var action: (() -> Void)?

    override init(frame: CGRect) {
        super.init(frame: frame)
        self.addTarget(self, action: #selector(pressed), for: .touchUpInside)
        self.isExclusiveTouch = true
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    @objc private func pressed() { self.action?() }
}

private final class GhostExceptionPeerItem: ListViewItem, ItemListRevealOptionsStatefulItem {
    let base: ListViewItem
    let sectionId: ItemListSectionId
    let hasActiveRevealOptions: Bool
    let editing: Bool
    let expanded: Bool
    let buttonTitle: String
    let theme: PresentationTheme
    let toggle: () -> Void
    private static let disclosureTag = 0x4a474558

    var neighborDescriptor: AnyEquatable { self.base.neighborDescriptor }
    var selectable: Bool { self.base.selectable }

    init(base: ListViewItem, sectionId: ItemListSectionId, editing: Bool, revealed: Bool,
         expanded: Bool, buttonTitle: String, theme: PresentationTheme, toggle: @escaping () -> Void) {
        self.base = base
        self.sectionId = sectionId
        self.editing = editing
        self.hasActiveRevealOptions = revealed
        self.expanded = expanded
        self.buttonTitle = buttonTitle
        self.theme = theme
        self.toggle = toggle
    }

    private func configure(_ node: ListViewItemNode, params: ListViewItemLayoutParams) {
        let host: UIView
        if let peerNode = node as? ItemListPeerItemNode {
            host = peerNode.controlsContainer.view
        } else {
            host = node.view
        }
        let button: GhostDisclosureButton
        if let current = host.viewWithTag(Self.disclosureTag) as? GhostDisclosureButton {
            button = current
        } else {
            button = GhostDisclosureButton(frame: .zero)
            button.tag = Self.disclosureTag
            host.addSubview(button)
        }
        button.frame = CGRect(x: max(0.0, params.width - params.rightInset - 44.0),
            y: floor((node.contentSize.height - 44.0) * 0.5), width: 44.0, height: 44.0)
        let previousTitle = button.accessibilityLabel
        button.action = self.toggle
        button.setImage(PresentationResourcesItemList.disclosureArrowImage(self.theme), for: .normal)
        button.imageView?.transform = CGAffineTransform(rotationAngle: self.expanded ? -.pi / 2.0 : .pi / 2.0)
        button.accessibilityLabel = self.buttonTitle
        button.accessibilityTraits = [.button]
        button.isHidden = self.editing || self.hasActiveRevealOptions
        // The peer row is one VoiceOver element. Preserve its profile activation
        // and native delete actions; expose expansion as a separate custom action.
        var actions = node.view.accessibilityCustomActions ?? []
        if let previousTitle = previousTitle { actions.removeAll(where: { $0.name == previousTitle }) }
        if !button.isHidden {
            actions.append(UIAccessibilityCustomAction(name: self.buttonTitle, actionHandler: { [toggle = self.toggle] _ in
                toggle()
                return true
            }))
        }
        node.view.accessibilityCustomActions = actions.isEmpty ? nil : actions
    }

    func nodeConfiguredForParams(async: @escaping (@escaping () -> Void) -> Void,
        params: ListViewItemLayoutParams, synchronousLoads: Bool, neighbors: ListViewItemNeighbors,
        completion: @escaping (ListViewItemNode, @escaping () -> (Signal<Void, NoError>?, (ListViewItemApply) -> Void)) -> Void) {
        self.base.nodeConfiguredForParams(async: async, params: params, synchronousLoads: synchronousLoads,
            neighbors: neighbors, completion: { node, getApply in
                completion(node, {
                    let (ready, apply) = getApply()
                    return (ready, { info in
                        apply(info)
                        self.configure(node, params: params)
                    })
                })
            })
    }

    func updateNode(async: @escaping (@escaping () -> Void) -> Void, node: @escaping () -> ListViewItemNode,
        params: ListViewItemLayoutParams, neighbors: ListViewItemNeighbors, animation: ListViewItemUpdateAnimation,
        completion: @escaping (ListViewItemNodeLayout, @escaping (ListViewItemApply) -> Void) -> Void) {
        self.base.updateNode(async: async, node: node, params: params, neighbors: neighbors,
            animation: animation, completion: { layout, apply in
                completion(layout, { info in
                    apply(info)
                    self.configure(node(), params: params)
                })
            })
    }

    func selected(listView: ListView) { self.base.selected(listView: listView) }
}

private enum GhostExceptionEntryId: Hashable {
    case add
    case explanation
    // Resolution changes replace the native node type (fallback vs avatar row).
    case peer(Int64, Bool)
    case flag(Int64, JerkgramGhostFlag)
    case remove(Int64)
}

private struct GhostExceptionEntry: ItemListNodeEntry {
    let stableId: GhostExceptionEntryId
    let index: Int
    let section: ItemListSectionId
    let peer: EnginePeer?
    let title: String
    let label: String
    let expanded: Bool
    let editing: Bool
    let revealed: Bool
    let dateTimeFormat: PresentationDateTimeFormat
    let nameOrder: PresentationPersonNameOrder

    static func < (lhs: GhostExceptionEntry, rhs: GhostExceptionEntry) -> Bool { lhs.index < rhs.index }

    func item(presentationData: ItemListPresentationData, arguments: Any) -> ListViewItem {
        let arguments = arguments as! GhostExceptionsArguments
        switch self.stableId {
        case .add:
            return ItemListPeerActionItem(presentationData: presentationData, systemStyle: .glass,
                icon: PresentationResourcesItemList.plusIconImage(presentationData.theme), title: self.title,
                sectionId: self.section, height: .compactPeerList, editing: false, action: arguments.add)
        case .explanation:
            return ItemListTextItem(presentationData: presentationData, text: .plain(self.title), sectionId: self.section)
        case let .peer(id, _):
            let base: ListViewItem
            if let peer = self.peer {
                base = ItemListPeerItem(presentationData: presentationData, systemStyle: .glass,
                    dateTimeFormat: self.dateTimeFormat, nameDisplayOrder: self.nameOrder,
                    context: arguments.context, peer: peer, presence: nil, text: .none, label: .none,
                    editing: ItemListPeerItemEditing(editable: true, editing: self.editing, revealed: self.revealed),
                    enabled: true, selectable: true, sectionId: self.section,
                    action: { arguments.open(peer) }, setPeerIdWithRevealedOptions: arguments.reveal,
                    removePeer: { _ in arguments.remove(id) })
            } else {
                // Never fabricate a peer object for removed or unavailable peers.
                base = ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass,
                    title: self.title, label: "", sectionId: self.section, style: .blocks, disclosureStyle: .none, action: nil)
            }
            return GhostExceptionPeerItem(base: base, sectionId: self.section, editing: self.editing && self.peer != nil,
                revealed: self.revealed, expanded: self.expanded, buttonTitle: self.label, theme: presentationData.theme,
                toggle: { arguments.expand(id) })
        case let .flag(id, flag):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass,
                title: self.title, label: self.label, sectionId: self.section, style: .blocks,
                action: { arguments.choose(id, flag) })
        case let .remove(id):
            return ItemListActionItem(presentationData: presentationData, systemStyle: .glass,
                title: self.title, kind: .destructive, alignment: .natural, sectionId: self.section,
                style: .blocks, action: { arguments.remove(id) })
        }
    }
}

public func jerkgramGhostExceptionsController(context: AccountContext) -> ViewController {
    let policy = JerkgramGhostModePolicy.shared
    let accountId = context.account.peerId.toInt64()
    policy.reload(accountPeerId: accountId)
    let stored = policy.peerOverrides(accountPeerId: accountId)
    let initial = GhostExceptionsState(peerIds: Set(stored.keys), overrides: stored)
    let stateValue = Atomic(value: initial)
    let statePromise = ValuePromise(initial, ignoreRepeated: true)
    let updateState: (@escaping (GhostExceptionsState) -> GhostExceptionsState) -> Void = { f in
        statePromise.set(stateValue.modify(f))
    }
    var presentImpl: ((ViewController, ViewControllerPresentationArguments?) -> Void)?
    var pushImpl: ((ViewController) -> Void)?
    let disposables = DisposableSet()
    let pickerDisposable = MetaDisposable()
    disposables.add(pickerDisposable)

    let arguments = GhostExceptionsArguments(context: context, add: {
        let data = context.sharedContext.currentPresentationData.with { $0 }
        let russian = data.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        let picker = context.sharedContext.makeContactMultiselectionController(ContactMultiselectionControllerParams(
            context: context, mode: .chatSelection(ContactMultiselectionControllerMode.ChatSelection(
                title: russian ? "Добавить исключения" : "Add Exceptions",
                searchPlaceholder: data.strings.PrivacySettings_SearchUsersPlaceholder,
                selectedChats: Set(), additionalCategories: nil, chatListFilters: nil,
                onlyUsers: false, disableChannels: true, disableBots: false, disableContacts: false)),
            filters: [.excludeSelf], alwaysEnabled: true))
        pickerDisposable.set((picker.result |> take(1) |> deliverOnMainQueue).start(next: { [weak picker] result in
            guard case let .result(peerIds, _) = result else { return }
            let ids = peerIds.compactMap { value -> Int64? in
                guard case let .peer(id) = value else { return nil }
                return id.toInt64()
            }
            // No arbitrary suppress/allow default: new peers expand with inherit.
            // A draft becomes persistent when the user picks an actual override.
            updateState { current in
                var state = current
                state.peerIds.formUnion(ids)
                state.expanded.formUnion(ids)
                return state
            }
            picker?.dismiss()
        }))
        presentImpl?(picker, ViewControllerPresentationArguments(presentationAnimation: .modalSheet))
    }, open: { peer in
        if let controller = context.sharedContext.makePeerInfoController(context: context,
            updatedPresentationData: nil, peer: peer, mode: .generic,
            avatarInitiallyExpanded: false, fromChat: false, requestsContext: nil) {
            pushImpl?(controller)
        }
    }, expand: { id in
        updateState { current in
            var state = current
            if state.expanded.contains(id) { state.expanded.remove(id) }
            else { state.expanded.insert(id) }
            return state
        }
    }, remove: { id in
        policy.removePeerOverride(accountPeerId: accountId, peerId: id)
        updateState { current in
            var state = current
            state.peerIds.remove(id)
            state.expanded.remove(id)
            state.overrides.removeValue(forKey: id)
            if state.revealed == id { state.revealed = nil }
            return state
        }
    }, reveal: { id, fromId in
        updateState { current in
            var state = current
            if (id == nil && fromId?.toInt64() == state.revealed) || (id != nil && fromId == nil) {
                state.revealed = id?.toInt64()
            }
            return state
        }
    }, choose: { id, flag in
        let data = context.sharedContext.currentPresentationData.with { $0 }
        let russian = data.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        let sheet = ActionSheetController(presentationData: data)
        var items: [ActionSheetItem] = [ActionSheetTextItem(title: ghostExceptionTitle(flag, russian: russian))]
        for value in [JerkgramGhostPeerOverride.inherit, .suppress, .allow] {
            items.append(ActionSheetButtonItem(title: ghostExceptionValue(value, russian: russian), action: { [weak sheet] in
                sheet?.dismissAnimated()
                // Ignore a stale sheet if its peer was removed while presented.
                guard stateValue.with({ $0.peerIds.contains(id) }) else { return }
                policy.update(accountPeerId: accountId, peerOverrides: [id: [flag: value]])
                let snapshot = policy.peerOverrides(accountPeerId: accountId)
                updateState { current in
                    var state = current
                    state.overrides = snapshot
                    return state
                }
            }))
        }
        sheet.setItemGroups([ActionSheetItemGroup(items: items), ActionSheetItemGroup(items: [
            ActionSheetButtonItem(title: data.strings.Common_Cancel, action: { [weak sheet] in sheet?.dismissAnimated() })
        ])])
        presentImpl?(sheet, nil)
    })

    let peers = statePromise.get()
    |> map { $0.peerIds }
    |> distinctUntilChanged
    |> mapToSignal { ids -> Signal<[Int64: EnginePeer], NoError> in
        if ids.isEmpty { return .single([:]) }
        return context.engine.data.subscribe(EngineDataMap(ids.map { TelegramEngine.EngineData.Item.Peer.Peer(id: EnginePeer.Id($0)) }))
        |> map { values -> [Int64: EnginePeer] in
            var result: [Int64: EnginePeer] = [:]
            for (id, maybePeer) in values {
                if let peer = maybePeer { result[id.toInt64()] = peer }
            }
            return result
        }
    }
    let signal = combineLatest(context.sharedContext.presentationData, statePromise.get(), peers)
    |> deliverOnMainQueue
    |> map { data, state, peers -> (ItemListControllerState, (ItemListNodeState, Any)) in
        let russian = data.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        var entries: [GhostExceptionEntry] = []
        func append(_ id: GhostExceptionEntryId, section: Int32, peer: EnginePeer? = nil,
            title: String = "", label: String = "", expanded: Bool = false, revealed: Bool = false) {
            entries.append(GhostExceptionEntry(stableId: id, index: entries.count, section: section,
                peer: peer, title: title, label: label, expanded: expanded, editing: state.editing,
                revealed: revealed, dateTimeFormat: data.dateTimeFormat, nameOrder: data.nameDisplayOrder))
        }
        append(.add, section: 0, title: russian ? "Добавить исключение" : "Add Exception")
        append(.explanation, section: 0, title: russian
            ? "Исключения действуют, когда режим призрака включён. По общей настройке — использовать переключатель аккаунта."
            : "Exceptions apply while Ghost Mode is on. Use account setting follows the account's switch.")
        for (index, id) in state.peerIds.sorted().enumerated() {
            let section = Int32(index + 1)
            let expanded = state.expanded.contains(id)
            append(.peer(id, peers[id] != nil), section: section, peer: peers[id],
                title: russian ? "Недоступный чат · \(id)" : "Unavailable chat · \(id)",
                label: expanded ? (russian ? "Свернуть настройки" : "Collapse settings")
                    : (russian ? "Развернуть настройки" : "Expand settings"),
                expanded: expanded, revealed: state.revealed == id)
            if expanded {
                for flag in ghostExceptionFlags {
                    append(.flag(id, flag), section: section, title: ghostExceptionTitle(flag, russian: russian),
                        label: ghostExceptionValue(state.overrides[id]?[flag] ?? .inherit, russian: russian))
                }
            }
            if expanded || state.editing {
                append(.remove(id), section: section, title: russian ? "Удалить исключение" : "Delete Exception")
            }
        }
        let navigationButton: ItemListNavigationButton? = state.peerIds.isEmpty ? nil : ItemListNavigationButton(
            content: .text(state.editing ? data.strings.Common_Done : data.strings.Common_Edit),
            style: state.editing ? .bold : .regular, enabled: true, action: {
                updateState { current in
                    var state = current
                    state.editing = !state.editing
                    state.revealed = nil
                    return state
                }
            })
        let presentation = ItemListPresentationData(data)
        return (ItemListControllerState(presentationData: presentation,
            title: .text(russian ? "Исключения" : "Exceptions"), leftNavigationButton: nil,
            rightNavigationButton: navigationButton, backNavigationButton: ItemListBackButton(title: data.strings.Common_Back),
            animateChanges: true),
            (ItemListNodeState(presentationData: presentation, entries: entries, style: .blocks,
                emptyStateItem: nil, animateChanges: true), arguments))
    }
    |> afterDisposed { disposables.dispose() }
    let controller = ItemListController(context: context, state: signal)
    presentImpl = { [weak controller] child, arguments in
        controller?.present(child, in: .window(.root), with: arguments)
    }
    pushImpl = { [weak controller] child in
        (controller?.navigationController as? NavigationController)?.pushViewController(child)
    }
    return controller
}
