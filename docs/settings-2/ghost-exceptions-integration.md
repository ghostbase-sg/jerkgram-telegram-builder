# Native inline ghost exceptions screen

Payload: `scripts/settings2_payload/JerkgramGhostExceptionsController.swift`.

Entry point:

```swift
public func jerkgramGhostExceptionsController(context: AccountContext) -> ViewController
```

Install into `submodules/SettingsUI/Sources/GhostBase/` and push the returned controller from the Ghost Mode exceptions row. The owning `AccountContext` determines the account identity once, using the full `context.account.peerId.toInt64()`. The controller uses `JerkgramGhostModePolicy.shared` from TelegramCore and reloads before its first snapshot. It does not add a master or child settings screen itself.

## Native API choices verified against the materialized 13.2 source

- List, navigation, grouped rows, flag disclosure rows, text, edit button, destructive actions and action sheets use Telegram `ItemListController`, `ItemListPeerItem`, `ItemListPeerActionItem`, `ItemListDisclosureItem`, `ItemListActionItem`, and `ActionSheetController`.
- Peer selection uses `context.sharedContext.makeContactMultiselectionController(ContactMultiselectionControllerParams(... mode: .chatSelection(ContactMultiselectionControllerMode.ChatSelection(...))))`. `onlyUsers: false`, `disableChannels: true`, `disableContacts: false`, and `.excludeSelf` follow Telegram's own selective privacy exceptions picker and admit contacts, private chats, basic groups and supergroups, excluding broadcast channels. The baseline picker also removes bots from its chat list when `disableChannels` is true; the payload preserves that native behavior. There is no fake contact list or visible fixture data.
- An actual resolved `EnginePeer` is displayed by `ItemListPeerItem`, so tapping the name/avatar invokes `context.sharedContext.makePeerInfoController(... mode: .generic ...)`. No username lookup or global active account is used.
- A private `GhostExceptionPeerItem` delegates native row configuration, update, selection and neighbor descriptors. A transparent 44×44 UIKit button overlays the native disclosure arrow in `ItemListPeerItemNode.controlsContainer`, leaving the normal row selection for profile opening. The native `.disclosure("")` label reserves the arrow area. The control stays with native content during swipe and hides during native editing/reveal. No shared peer item is changed and no replacement avatar/name/separator is drawn.
- VoiceOver retains the peer's profile activation and native delete actions, adding an Expand/Collapse settings custom action. The separate disclosure control has its own accessibility label. Repeat updates remove its previous custom action before adding the new one.
- Each expanded peer inserts exactly seven flag rows into the same ItemList: read receipts, typing, recording, uploading, sticker, game, emoji activity. The native action sheet offers Use account setting / Hide / Show. There are no per-peer presence or scheduled-send controls.
- Native swipe/Edit deletion works for resolved peers. Expanded rows also offer a native Delete Exception action. Editing exposes that action for unresolved peers as well.

## Persistence and unavailable peers

Picking a peer creates a local draft and expands it without changing effective privacy behavior. Choosing Hide or Show persists that peer's override. Picking Use account setting removes that flag override; with all seven inherited there is no persistent exception, per the policy contract. Drafts remain editable during this screen session and disappear when it is reopened unless an override was configured. The picker never invents a new default suppression value.

Only selected/stored stable peer IDs are requested with `EngineDataMap(TelegramEngine.EngineData.Item.Peer.Peer(...))`. No history scan, all-chat scan, username resolution, timer or new global observer is introduced. The peer subscription switches only when the selected ID set changes. Its owning ItemList state signal disposes that subscription on teardown; the picker result is owned by a MetaDisposable in the screen's DisposableSet.

Missing or deleted peer records render `Unavailable chat · <full stable ID>` with an expandable settings control and removable exception. No synthetic `TelegramUser`/`TelegramGroup` is manufactured, and an unavailable profile is not pushed. Resolution status participates in the peer row's stable identifier so replacing a fallback disclosure row with an avatar peer row creates the correct native node class rather than sending it an incompatible update.

All policy writes use the captured account identity and the selected peer's full Int64 identity. Stale action sheets check that their peer is still selected before applying. Presence and scheduled-send remain account-global. The screen explains that exceptions apply while the master is enabled.

## Build dependencies

The current `SettingsUI/BUILD` uses `glob(["Sources/**/*.swift"])`, so copying this payload into its Sources tree picks it up. Its existing deps already include all imports:

- AsyncDisplayKit, Display, SwiftSignalKit
- TelegramCore, TelegramPresentationData, TelegramUIPreferences
- ItemListUI, ItemListPeerItem, ItemListPeerActionItem
- PresentationDataUtils, AccountContext

The Foundation policy must be installed in TelegramCore before this UI is compiled. This file imports no TelegramUI module; peer info and picker factories are accessed through AccountContext to preserve module direction.

## Verification status and required device checks

Signatures, enum cases, picker behavior, row constructors, node update callbacks, peer data map API and SettingsUI dependencies were checked against the read-only materialized 13.2 sources. Whitespace validation passes. This workspace has no xcrun or Swift compiler, so **native compilation, layout and interaction are unverified**. There is no simulator or app build claim.

On the designated Mac, compile through the normal staged pipeline and verify both themes, Russian/English, large text and long names. Record frames for expansion/collapse and editing per the source AGENTS instructions. Verify profile versus arrow touch targets, native selection of contacts/private chats/groups, all three flag choices, persistence after reopening, same peer in two accounts with different overrides, master-off behavior, swipe/Edit deletion, missing peer fallback and teardown after presenting/dismissing the picker. Confirm the disclosure control and native custom actions with VoiceOver.
