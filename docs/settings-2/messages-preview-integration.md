# Native Messages preview integration

Payload: `scripts/settings2_payload/JerkgramMessagesPreviewItem.swift`. Install alongside the Settings2 controller in `submodules/SettingsUI/Sources/Jerkgram/` through the installer. Source checkout remains read-only.

## Same-module initializer

```swift
JerkgramMessagesPreviewItem(
    context: context,
    presentationData: presentationData,
    showDeleted: state.showDeleted,
    showEditHistory: state.showEditHistory,
    portableReply: state.portableReply,
    sectionId: sectionId,
    presentController: { controller in
        ownerController.present(controller, in: .window(.root), with: nil)
    }
)
```

The class and initializer are internal to SettingsUI and conform to `ListViewItem` and `ItemListItem`. Supply the current values in the owner's normal ItemList entry builder and ensure equality includes all three booleans. The names `state` and `ownerController` above describe the caller's state/controller, not additional payload types. Keep the owner reference weak in the presentation closure if the controller retains the list state.

Only one list entry is needed. It renders three short text messages (two when deleted display is disabled), in one conversation. Rebuilding creates the required count of native preview nodes, avoiding the existing theme preview's fixed-count node reuse. Node configuration waits for every asynchronous native callback before returning a complete layout. The item remains retained by its node for menu actions.

## Actual native owners and access

`SettingsUI/Sources/Themes/ThemeSettingsChatPreviewItem.swift` was inspected first. Its internal message model supports only plain text and ordinary replies, hardcodes empty attributes and disables interaction. It cannot demonstrate real deleted-message or portable-reply rendering directly.

The adapter instead calls the existing public `AccountContext.SharedAccountContext.makeChatMessagePreviewItem(...)` protocol method for every bubble. The implementation is `TelegramUI/Sources/SharedAccountContext.swift`, delegating to the actual `ChatMessageItemImpl` and native bubble/content nodes. The adapter does not draw bubble shapes, text, timestamps, reply headers or quotes. It follows the native theme preview's inverted container arrangement and native `ListViewItemNode.updateFrame` layout contract.

No owner export or source-module edit is required. The native preview factory intentionally has an empty `openMessageContextMenu` callback. The adapter adds a local gesture target to the edited sample row and creates the standard Telegram `ContextUI.makeContextController` reference menu. Its only action is the localized “История изменений” / “Edit history”. Selecting it opens a native `ActionSheetController` with the two sample versions and Close. This menu is attached only to the sample; no real chat context menu is changed. VoiceOver can activate the same row action.

## Real feature semantics represented

- Deleted sample carries public `TelegramCore.GhostBaseMessageAttribute(isDeleted: true)`. The actual `ChatMessageBubbleItemNode` uses this attribute for its 0.55 deleted content/background alpha. Disabling `showDeleted` removes that sample from the preview model; enabling restores it.
- Edited sample carries public `EditedMessageAttribute` and `GhostBaseMessageAttribute` with original/current texts and history dates. `showEditHistory` controls whether the sample exposes its history gesture/menu. The normal native “edited” timestamp indicator remains an actual edited-message indicator.
- Portable reply follows `TelegramCore/Sources/PendingMessages/EnqueueMessage.swift`, `ghostBaseResolveDeletedReplies` / `ghostBaseBuildPortableDeletedReply`: replying to a locally retained deleted message transports a copy of its author and original content in a `BlockQuote` entity, followed by the user's reply, and removes the server reply reference. The preview uses this actual text/entity shape when `portableReply` is enabled. The author's name is bold; all entity ranges use UTF-16. It deliberately does not use a `ReplyMessageAttribute` in this mode.
- With portable reply disabled, the same outgoing sample has a normal `ReplyMessageAttribute` and an associated local source, matching the unconverted outgoing reply shape. The quoted source remains available locally even when its separate row is hidden. This illustrates local retained context; the preview makes no claim that a remote recipient can recover a deleted server message.

This is a short text-only example of portable deleted replies. Media recovery, source entity preservation, caption limits and author mentions are handled by the real enqueue implementation and are outside this compact sample. The real conversion also requires retained-message saving to be enabled; the preview assumes a retained source exists.

## Dependencies

Direct imports already appear in 13.2 SettingsUI BUILD:

- `//submodules/AsyncDisplayKit:AsyncDisplayKit`
- `//submodules/SSignalKit/SwiftSignalKit:SwiftSignalKit`
- `//submodules/Display:Display`
- `//submodules/TelegramCore:TelegramCore`
- `//submodules/TelegramPresentationData:TelegramPresentationData`
- `//submodules/ItemListUI:ItemListUI`
- `//submodules/AccountContext:AccountContext`
- `//submodules/ContextUI:ContextUI`

Foundation/UIKit are system frameworks. No new BUILD dependency, direct Postbox import, or TelegramUI dependency is needed. `EngineMessage.Attribute`, `EngineRawMessage`, `EngineRawPeer` and `EngineSimpleDictionary` are the existing TelegramEngine facades exported by TelegramCore.

## Verification limits and release checks

API signatures, typealiases and dependency edges were checked against the actual 13.2 files. The host has no Swift/Xcode/iOS runtime, so this payload has not been compiled, run or visually verified. No mock framework tests or screenshot substitute are supplied.

Before release, compile the full target with SettingsUI's warnings-as-errors gate. In RU/EN and light/dark themes, verify one compact sample, deletion hide/restore, native history menu after long press, both version strings, copied-context BlockQuote versus ordinary reply header, large text, repeated state updates, scrolling and VoiceOver. Record/evaluate opening and closing frames according to source AGENTS.md. Confirm history presentation follows context-menu dismissal cleanly on a device.
