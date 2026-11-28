import Foundation
import UIKit
import AsyncDisplayKit
import SwiftSignalKit
import Display
import TelegramCore
import TelegramPresentationData
import ItemListUI
import AccountContext
import ContextUI

// Settings-only sample data: never inserted into the account or sent to a peer.
final class JerkgramMessagesPreviewItem: ListViewItem, ItemListItem {
    let context: AccountContext
    let presentationData: PresentationData
    let showDeleted: Bool
    let showEditHistory: Bool
    let portableReply: Bool
    let sectionId: ItemListSectionId
    let presentController: (ViewController) -> Void

    init(context: AccountContext, presentationData: PresentationData, showDeleted: Bool, showEditHistory: Bool, portableReply: Bool, sectionId: ItemListSectionId, presentController: @escaping (ViewController) -> Void) {
        self.context = context
        self.presentationData = presentationData
        self.showDeleted = showDeleted
        self.showEditHistory = showEditHistory
        self.portableReply = portableReply
        self.sectionId = sectionId
        self.presentController = presentController
    }

    func nodeConfiguredForParams(async: @escaping (@escaping () -> Void) -> Void, params: ListViewItemLayoutParams, synchronousLoads: Bool, neighbors: ListViewItemNeighbors, completion: @escaping (ListViewItemNode, @escaping () -> (Signal<Void, NoError>?, (ListViewItemApply) -> Void)) -> Void) {
        Queue.mainQueue().async {
            let node = JerkgramMessagesPreviewNode()
            node.configure(item: self, params: params, neighbors: neighbors, completion: { layout, apply in
                node.contentSize = layout.contentSize
                node.insets = layout.insets
                completion(node, { (nil, { _ in apply() }) })
            })
        }
    }

    func updateNode(async: @escaping (@escaping () -> Void) -> Void, node: @escaping () -> ListViewItemNode, params: ListViewItemLayoutParams, neighbors: ListViewItemNeighbors, animation: ListViewItemUpdateAnimation, completion: @escaping (ListViewItemNodeLayout, @escaping (ListViewItemApply) -> Void) -> Void) {
        Queue.mainQueue().async {
            guard let node = node() as? JerkgramMessagesPreviewNode else { return }
            node.configure(item: self, params: params, neighbors: neighbors, completion: { layout, apply in
                completion(layout, { _ in apply() })
            })
        }
    }

    var russian: Bool { self.presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru") }
    var original: String { self.russian ? "Встречаемся в 18:00." : "Let's meet at 18:00." }
    var edited: String { self.russian ? "Встречаемся в 19:00." : "Let's meet at 19:00." }
    var deleted: String { self.russian ? "Я забронировала столик." : "I booked a table." }
    var reply: String { self.russian ? "Спасибо, до встречи!" : "Thanks, see you there!" }
    var author: String { self.russian ? "Анна" : "Anna" }
    var historyTitle: String { self.russian ? "История изменений" : "Edit history" }

    func sampleMessages() -> [EngineMessage] {
        let peerId = EnginePeer.Id(namespace: Namespaces.Peer.CloudUser, id: EnginePeer.Id.Id._internalFromInt64Value(1))
        let otherPeerId = EnginePeer.Id(namespace: Namespaces.Peer.CloudUser, id: EnginePeer.Id.Id._internalFromInt64Value(2))
        let authorPeer = TelegramUser(id: peerId, accessHash: nil, firstName: self.author, lastName: "", username: nil, phone: nil, photo: [], botInfo: nil, restrictionInfo: nil, flags: [], emojiStatus: nil, usernames: [], storiesHidden: nil, nameColor: nil, backgroundEmojiId: nil, profileColor: nil, profileBackgroundEmojiId: nil, subscriberCount: nil, verificationIconFileId: nil)
        let outgoingPeer = TelegramUser(id: otherPeerId, accessHash: nil, firstName: "", lastName: "", username: nil, phone: nil, photo: [], botInfo: nil, restrictionInfo: nil, flags: [], emojiStatus: nil, usernames: [], storiesHidden: nil, nameColor: nil, backgroundEmojiId: nil, profileColor: nil, profileBackgroundEmojiId: nil, subscriberCount: nil, verificationIconFileId: nil)
        var peers = EngineSimpleDictionary<EnginePeer.Id, EngineRawPeer>()
        peers[peerId] = authorPeer
        peers[otherPeerId] = outgoingPeer
        func message(id: Int32, text: String, outgoing: Bool = false, attributes: [EngineMessage.Attribute] = [], associated: EngineSimpleDictionary<EngineMessage.Id, EngineRawMessage> = EngineSimpleDictionary()) -> EngineRawMessage {
            return EngineRawMessage(stableId: UInt32(id), stableVersion: 0, id: EngineMessage.Id(peerId: peerId, namespace: 0, id: id), globallyUniqueId: nil, groupingKey: nil, groupInfo: nil, threadId: nil, timestamp: 66000 + id * 60, flags: outgoing ? [] : [.Incoming], tags: [], globalTags: [], localTags: [], customTags: [], forwardInfo: nil, author: outgoing ? outgoingPeer : authorPeer, text: text, attributes: attributes, media: [], peers: peers, associatedMessages: associated, associatedMessageIds: [], associatedMedia: [:], associatedThreadInfo: nil, associatedStories: [:])
        }
        let deleted = message(id: 1, text: self.deleted, attributes: [GhostBaseMessageAttribute(originalText: self.deleted, editHistoryTexts: [], editHistoryDates: [], isDeleted: true, deletedAt: 66120)])
        let edited = message(id: 2, text: self.edited, attributes: [
            EditedMessageAttribute(date: 66200, isHidden: false),
            GhostBaseMessageAttribute(originalText: self.original, editHistoryTexts: [self.original, self.edited], editHistoryDates: ["18:00", "18:01"], isDeleted: false, deletedAt: 0)
        ])
        var messages: [EngineMessage] = []
        if self.showDeleted { messages.append(EngineMessage(deleted)) }
        messages.append(EngineMessage(edited))
        if self.portableReply {
            // Same text transport as ghostBaseBuildPortableDeletedReply: author and
            // source in a BlockQuote, then user text. No server reply reference.
            let quote = self.author + "\n" + self.deleted
            let entities = [
                MessageTextEntity(range: 0 ..< (self.author as NSString).length, type: .Bold),
                MessageTextEntity(range: 0 ..< (quote as NSString).length, type: .BlockQuote(isCollapsed: false))
            ]
            messages.append(EngineMessage(message(id: 3, text: quote + "\n\n" + self.reply, outgoing: true, attributes: [TextEntitiesMessageAttribute(entities: entities)])))
        } else {
            var associated = EngineSimpleDictionary<EngineMessage.Id, EngineRawMessage>()
            associated[deleted.id] = deleted
            messages.append(EngineMessage(message(id: 3, text: self.reply, outgoing: true, attributes: [ReplyMessageAttribute(messageId: deleted.id, threadMessageId: nil, quote: nil, isQuote: false, innerSubject: nil)], associated: associated)))
        }
        return messages
    }

    func openHistory(from view: UIView) {
        guard self.showEditHistory else { return }
        let action = ContextMenuActionItem(text: self.historyTitle, icon: { _ in nil }, action: { [weak self] _, dismiss in
            dismiss(.default)
            self?.presentHistory()
        })
        let controller = makeContextController(presentationData: self.presentationData, source: .reference(JerkgramPreviewContextSource(view: view)), items: .single(ContextController.Items(content: .list([.action(action)]))))
        self.presentController(controller)
    }

    private func presentHistory() {
        let sheet = ActionSheetController(presentationData: self.presentationData)
        sheet.setItemGroups([
            ActionSheetItemGroup(items: [
                ActionSheetTextItem(title: "**\(self.historyTitle)**"),
                ActionSheetTextItem(title: "18:00\n\(self.original)", font: .large, parseMarkdown: false),
                ActionSheetTextItem(title: "18:01\n\(self.edited)", font: .large, parseMarkdown: false)
            ]),
            ActionSheetItemGroup(items: [ActionSheetButtonItem(title: self.russian ? "Закрыть" : "Close", action: { [weak sheet] in sheet?.dismissAnimated() })])
        ])
        self.presentController(sheet)
    }
}

private final class JerkgramPreviewContextSource: ContextReferenceContentSource {
    private let view: UIView
    init(view: UIView) { self.view = view }
    func transitionInfo() -> ContextControllerReferenceViewInfo? {
        return ContextControllerReferenceViewInfo(referenceView: self.view, contentAreaInScreenSpace: mainWindowScreenBounds)
    }
}

private final class JerkgramPreviewHistoryTarget: UIView {
    var action: (() -> Void)?
    override init(frame: CGRect) {
        super.init(frame: frame)
        self.backgroundColor = .clear
        self.addGestureRecognizer(UILongPressGestureRecognizer(target: self, action: #selector(self.longPress(_:))))
        self.isAccessibilityElement = true
        self.accessibilityTraits = .button
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    @objc private func longPress(_ recognizer: UILongPressGestureRecognizer) {
        if recognizer.state == .began { self.action?() }
    }
    override func accessibilityActivate() -> Bool { self.action?(); return true }
}

private final class JerkgramMessagesPreviewNode: ListViewItemNode {
    private let container = ASDisplayNode()
    private var messageNodes: [ListViewItemNode] = []
    // Keep the latest immutable item alive for the preview's menu callbacks.
    private var item: JerkgramMessagesPreviewItem?

    init() {
        super.init(layerBacked: false)
        self.container.subnodeTransform = CATransform3DMakeRotation(.pi, 0.0, 0.0, 1.0)
        self.addSubnode(self.container)
        self.clipsToBounds = true
    }

    func configure(item: JerkgramMessagesPreviewItem, params: ListViewItemLayoutParams, neighbors: ListViewItemNeighbors, completion: @escaping (ListViewItemNodeLayout, @escaping () -> Void) -> Void) {
        let data = item.presentationData
        let messages = Array(item.sampleMessages().reversed())
        let items = messages.map { message in
            item.context.sharedContext.makeChatMessagePreviewItem(context: item.context, messages: [message], theme: data.theme, strings: data.strings, wallpaper: data.chatWallpaper, fontSize: data.chatFontSize, chatBubbleCorners: data.chatBubbleCorners, dateTimeFormat: data.dateTimeFormat, nameOrder: data.nameDisplayOrder, forcedResourceStatus: nil, tapMessage: nil, clickThroughMessage: nil, backgroundNode: nil, availableReactions: nil, accountPeer: nil, isCentered: false, isPreview: true, isStandalone: false, rank: nil, rankRole: nil, isGiftMessageComposerPreview: false, activateGiftMessageInput: nil)
        }
        var nodes: [ListViewItemNode] = []
        func next(_ index: Int) {
            if index == items.count {
                let height = nodes.reduce(CGFloat(8.0)) { $0 + $1.frame.height }
                let facets = itemListNeighbors(item: item, topFacet: neighbors.previous?.base(ItemListNeighborFacet.self), bottomFacet: neighbors.next?.base(ItemListNeighborFacet.self))
                let layout = ListViewItemNodeLayout(contentSize: CGSize(width: params.width, height: height), insets: itemListNeighborsGroupedInsets(facets, params))
                completion(layout, { [weak self] in
                    guard let self else { return }
                    self.item = item
                    self.backgroundColor = data.theme.chatList.backgroundColor
                    self.messageNodes.forEach { $0.removeFromSupernode() }
                    self.messageNodes = nodes
                    self.container.frame = CGRect(origin: .zero, size: layout.contentSize)
                    var y: CGFloat = 4.0
                    for node in nodes {
                        self.container.addSubnode(node)
                        node.updateFrame(CGRect(x: 0.0, y: y, width: node.frame.width, height: node.frame.height), within: layout.size)
                        y += node.frame.height
                    }
                })
                return
            }
            items[index].nodeConfiguredForParams(async: { $0() }, params: params, synchronousLoads: true, neighbors: ListViewItemNeighbors(previous: nil, next: nil), completion: { node, apply in
                apply().1(ListViewItemApply())
                node.isUserInteractionEnabled = false
                if messages[index].id.id == 2 && item.showEditHistory {
                    node.isUserInteractionEnabled = true
                    let target = JerkgramPreviewHistoryTarget(frame: node.bounds)
                    target.autoresizingMask = [.flexibleWidth, .flexibleHeight]
                    target.accessibilityLabel = item.edited
                    target.accessibilityHint = item.historyTitle
                    target.action = { [weak item, weak target] in
                        guard let target else { return }
                        item?.openHistory(from: target)
                    }
                    node.view.addSubview(target)
                }
                nodes.append(node)
                next(index + 1)
            })
        }
        next(0)
    }
}
