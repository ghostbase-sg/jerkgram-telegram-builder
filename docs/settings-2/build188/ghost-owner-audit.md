# Build 188 — Ghost exceptions: functional owners and P0 investigation

## Scope and evidence boundary

Read-only source investigation; no Swift changes, compilation, device execution, commits or publication were performed. Historical sources are `artifacts/settings2-rework/build186-final-source` (owner-confirmed working interactions) and `artifacts/settings2-build187/final-source` (owner-reported regression). Module paths below are under `submodules/` in those roots unless stated otherwise. Original UI was inspected using **git show**, not the modified working tree, from `../analytics-v3-source-13.2` at `24638bc69bd083981b178dd1e7f921eebbf7fc46`.

There is no matching Build 187 Jerkgram crash report available to this investigation. The supplied Whitegram report is not evidence of this application's failing stack. Consequently the observed termination mechanism remains unconfirmed. A concrete newly introduced **main-thread lock reentry** path is established by the source; a resulting hang/watchdog termination is the leading explanation to verify, not a proven crash-log diagnosis.

## Functional source owners

| Responsibility | Concrete owner and call chain | Preservation requirement |
| --- | --- | --- |
| Open exceptions | `SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift`: `settings2GhostExceptions` action → `jerkgramGhostExceptionsController(context:)` (Build 187 line 3627) → navigation push | Keep existing account context and presentation route. |
| Screen state | `SettingsUI/Sources/Jerkgram/JerkgramGhostExceptionsController.swift`: `GhostExceptionsState`, `Atomic`, `ValuePromise(ignoreRepeated: true)`, `updateState` | Keep peer IDs, expanded/edit/reveal state, override dictionary and stable entry IDs. |
| Toggle | `GhostExceptionEntry.item` `.flag` → `ItemListSwitchItem.updated` → `arguments.choose(id, flag, value ? .suppress : .allow)` | Preserve the three-state choice owner; Bool is only the displayed effective switch value. |
| Whole-row toggle | `.flag` action → `arguments.choose(id, flag, self.value ? .allow : .suppress)` | Keep independent from reset. Existing closure uses rendered value; rapid taps before rerender need device verification. |
| Reset in working 186 | `.resetFlag(id, flag)` → `ItemListDisclosureItem(... disclosureStyle: .none)` → `arguments.choose(id, flag, .inherit)` | Keep this working action available until a safe compact replacement is demonstrated. |
| Reset in 187 | `.flag.textAction` → added `ItemListSwitchItemNode.jerkgramTextActionPressed()` → same `arguments.choose(..., .inherit)` | Functional destination retained, but interaction owner is newly custom code in a shared component. |
| Persist choice | `choose`: validate peer membership → `policy.update(accountPeerId:peerOverrides:)` → `policy.peerOverrides` → `updateState` | Do not replace the store, schema or callback. 187 adds `state.inheritedValues = inheritedValues()` inside this closure; the entire handler is **not byte-identical** to 186. Core guard/write/read/update sequence is retained. |
| Delete exception | `remove` → `policy.removePeerOverride` → remove peer/expanded/override/reveal from local state | Preserve both storage and draft cleanup. |
| Store and effective runtime value | `TelegramCore/Sources/JerkgramGhostModePolicy.swift`: account-scoped defaults, serialized cache, `configuredValue`, `shouldSuppress` | This file is byte-identical between 186 and 187: SHA-256 `916744c3caa43722e7e2160d1e44bd9c938495ff8a0adfac517129291a6a03de`. No evidence justifies rewriting it for subtitle placement. |
| Runtime consumers | `Account/Account.swift`: `JerkgramActivityGhostRuntime.shouldSuppress` maps typing/recording/upload/sticker/game/emoji into policy; read receipt/content/story owners include `State/SynchronizePeerReadState.swift`, `State/ManagedSynchronizeConsumeMessageContentsOperations.swift`, `TelegramEngine/Messages/ApplyMaxReadIndexInteractively.swift`, `MarkMessageContentAsConsumedInteractively.swift`, `Stories.swift` | Leave runtime hooks and account registration/lifetime untouched. |

`JerkgramGhostModePolicy` stores `jerkgram.account.<canonical-account-peer-id>.setting.jerkgram.GhostMode.Exceptions`; peer keys are canonical `PeerId.toInt64()` strings. `.suppress` persists `true`, `.allow` persists `false`, `.inherit` removes only that flag; an empty peer dictionary is removed. Seven peer flags are supported; presence and scheduled send are deliberately excluded. Missing overrides inherit `configuredValue`; runtime `shouldSuppress` additionally honors validity/master enable. No storage conversion is required.

New peers remain temporary local drafts until an explicit choice. Resetting the last override can leave a draft visible until close, but that all-inherit peer is not persisted. This historical behavior is distinct from persistence failure.

## Build 187 delta and probable failure chain

187 removes reset rows, adds an accent subtitle button to shared `ItemListSwitchItem`, adds `inheritedValues` snapshots, changes controller type to `GhostExceptionsListController`, refreshes in `viewWillAppear`, and registers unfiltered `UserDefaults.didChangeNotification` and foreground observers. The broad defaults observer, rather than a change to the unchanged policy store, creates the strongest concrete failure path.

Build 187 controller lines 316–321 claim that `Queue.mainQueue().async` postpones the refresh until after a policy write unlocks. **That claim is false for this Queue implementation.** Pinned `submodules/SSignalKit/SwiftSignalKit/Source/Queue.swift` lines 50–65:

```swift
// isCurrent(): true for special main queue when Thread.isMainThread
public func async(_ f: @escaping () -> Void) {
    if self.isCurrent() {
        f()
    } else {
        self.nativeQueue.async(execute: f)
    }
}
```

The final-source SSignalKit directory points to the same source dependency. `justDispatch` (lines 76–78), unlike `async`, always dispatches. Changing dispatch is a possible targeted experiment, but is not needed to recover the historical observer-free interaction and should not be bundled with new UI work.

Source-established conditional execution path:

1. Main-thread UISwitch, row or subtitle target invokes `arguments.choose` (controller lines 128–135, 222–231); deleting an exception also writes through the same policy lock.
2. `policy.update` acquires its nonrecursive `NSLock` (policy lines 199–200), builds the dictionary and calls `writeOverrides`.
3. `writeOverrides` executes `defaults.set` (line 245) **before** the deferred unlock at the end of `update`.
4. If `UserDefaults.didChangeNotification` is delivered during that write on main, the new `.main` observer runs; its `Queue.mainQueue().async` executes inline, not later.
5. `refreshInheritance` immediately calls `policy.reload` (controller line 305); `reload` attempts the same `NSLock` at policy line 150. The writer cannot finish/unlock because the callback is waiting on that lock.

The queue behavior, lock ownership, and observer route are concrete. Actual defaults notification timing and the reported process exit require device/log confirmation. This explains a frozen main thread and potentially watchdog termination; it does not establish an EXC_BAD_ACCESS or selector exception. Do not label it a proven synchronous crash. A second concern is background defaults writers with main-queue notification delivery: whether posting waits for main must be established from a real stack before asserting a cross-thread cycle.

## Separately checked: notification loops

`refreshInheritance` performs `reload`, cache reads, and local state updates. `reload/readStored` read defaults and update memory; they do not call `defaults.set`. Therefore no self-sustaining write→notification→write loop was found in this controller. `ValuePromise(ignoreRepeated: true)` also filters equal state. The observer listens to **all** defaults changes (`object: nil`), however, so unrelated writes can refresh this account unnecessarily and can enter the lock path above. Multiple live exception controllers multiply observers. Removing the unnecessary subscription is safer than redesigning synchronization as part of layout.

## Separately checked: lifecycle and thread ownership

Observer closures and their queued closure capture controller weakly; controller `deinit` removes the tokens. `refreshInheritance` captures policy/state and account ID, not a strong controller reference. No direct controller→closure→controller retention cycle or unowned-controller access was found. Picker result captures picker weakly; signal disposal disposes the picker subscription. This does not prove every surrounding framework's lifetime, but the new code does not supply an evident deallocation crash chain.

List state mapping uses `deliverOnMainQueue`; switch/subtitle target callbacks and `viewWillAppear` originate on main, and the added observer requests `.main`. `ItemListSwitchItem` schedules node update completion on main. No source evidence identifies the new subtitle apply as an off-main UIKit mutation. The verified problem is **reentrant work on main**, not absence of a main queue hop. `Atomic.modify` runs its transform while holding its own mutex; 187's new policy read inside that transform is additional lock coupling, but no independent cycle was established after excluding the notification route. Keep those owners separate during recovery.

## Separately checked: hit targets and ordinary switch impact

187 adds a transparent `HighlightTrackingButtonNode` above the measured subtitle (`ItemListSwitchItem.swift` lines 573–595). Its frame spans subtitle width from subtitle top to row bottom; this is not an original Telegram switch subtitle action. It is removed on inheritance and its highlight closure is weak. The target invokes the current item's reset action, guarded for enabled/locked state. Nominal text width reserves switch space, but that does not establish independence under animation, larger fonts or rapid mutation; no iPhone hit testing was performed.

Whole-row selection, UISwitch valueChanged, disabled switch gesture, reset button and accessibility activation are separate routes. The added button is brought to front; accessibility excludes subtitle from the row label and exposes a second button. Touch propagation/cancellation and VoiceOver focus when the reset node disappears need actual execution. No direct crash-producing selector mismatch was found: `jerkgramTextActionPressed` exists and is `@objc`.

The new initializer argument defaults to nil, so ordinary switch callers do not request a reset button. This is a source compatibility statement, **not** proof that a shared component modification has zero runtime impact. The Build 186 switch file already contains Jerkgram inline-disclosure adaptations and cannot be described as pristine Telegram.

## Original UI owners and compact-action limitation

All references in this section were read from pinned git objects. These are separate UI capabilities, not interchangeable owners:

| Original owner | Exact capability / original usage | Integration conclusion |
| --- | --- | --- |
| `ItemListUI/Sources/Items/ItemListSwitchItem.swift` | `text`, `textColor`, `updated`, optional row `action`; passive subtitle rendered by `TextNode`, independent native `SwitchNode`, standard neighbors/masks/layout | Direct original switch implementation exists, but **no subtitle action** parameter or original subtitle gesture owner. 187's added overlay is an adaptation, not direct reuse. |
| `ItemListUI/Sources/Items/ItemListTextItem.swift` | `.markdown` → Markdown URL attribute (184–187) → native `TapLongTapOrDoubleTapGestureRecognizer` (144–153) → `attributesAtPoint` → `linkAction(.tap(url))` (270–280); link highlighting and `applyAccessibilityText` (226–234). `Privacy and Security/GlobalAutoremoveScreen.swift` `.info` at143–145 supplies a real `linkAction`. | Genuine reusable compact **separate footer** action with full native machinery; it does not place a link inside a switch row. Injecting it into switch geometry would be a new composition and needs approval/verification, not a claim of unchanged native behavior. |
| `ItemListUI/Sources/Items/ItemListMultilineTextItem.swift` | Native multiline entity text, action, `linkItemAction`, recognizer/highlights; own ListView item and grouped-row layout | Separate row, no native switch/subtitle assembly. |
| `ItemListUI/Sources/Items/ItemListExpandableSwitchItem.swift` | Native switch plus expandable selectable subitems and original subitem action/check layout | Subitems are independent checked rows, not a compact reset subtitle. Reinterpreting them would change visible behavior. |
| `TelegramUI/Components/ListSwitchItemComponent/Sources/ListSwitchItemComponent.swift` | Title + `SwitchComponent`, fixed original row semantics | No subtitle or subtitle link callback. |
| `TelegramUI/Components/ListActionItemComponent/Sources/ListActionItemComponent.swift` | Arbitrary title component and native `.toggle(Toggle)` accessory; actual `SwitchNode` callback at1009–1017 | Tempting to use a markdown title with a second line, but **titleView.isUserInteractionEnabled = false** at1209. A title's `MultilineTextComponent.tapAction` alone cannot provide the independent touch target. Enabling that requires modifying shared interaction behavior. |
| `SettingsUI/Sources/Privacy and Security/RecentSessionScreen.swift` | Header description uses genuine `MultilineTextComponent` subtitle highlight/tap actions at547–555, separate from title and client list | Actual interactive subtitle owner, but a centered sheet header without a switch/list-row owner. Moving its text into a switch row does not transfer its surrounding layout or interaction contract. |
| `TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/ListItems/PeerInfoScreenSwitchItem.swift` | Peer-info text and switch row | No independent subtitle reset API. |

**Decision:** no safely demonstrated original composed owner for the exact “title + full switch + independent compact reset directly beneath title” was found. This is a limitation of the inspected owners, not proof no such implementation exists anywhere in Telegram. Preserve the working 186 reset row until a complete original composition can be demonstrated; do not invent another overlay, new state model or subscriptions to satisfy compactness. A standalone native markdown footer is an available alternative if the owner accepts its original separate-item placement, but is not implemented or represented as the requested same-row result.

## Isolated recovery recommendation and verification gate

First recovery commit should address the independently justified P0 without changing policy storage/runtime or doing visual work. The narrow source experiment is removing the newly added observer registration loop (187 controller lines 316–323). The existing UI still has its direct `choose` state update; the existing `viewWillAppear` refresh can update inheritance on return. This breaks the verified notification→reload-under-lock route without rewriting the historical mutation owner. Do not present this source experiment as a device-confirmed fix.

For the requested historical functional checkpoint, restore the Build 186 exception controller's state/handlers/reset-row assembly and remove only 187 subtitle-action additions from the shared switch file. That is a broader, explicitly historical rollback (two independently reviewable source deltas), not a native compact redesign. Retain unrelated 186 inline-disclosure code until its separate owner task. The byte-identical policy and runtime hooks require no rollback or schema change. Neither rollback was performed in this audit. If preserving 187 snapshots/`viewWillAppear` is chosen for the narrow experiment, document the retained differences rather than claiming exact Build 186 restoration.

After P0 recovery, stop at a verified functional checkpoint before attempting subtitle changes. Required native execution: inherit with global false/true → explicit suppress → explicit allow → inherit; repeated/rapid toggle and reset; multiple peers and flags; remove/reset-last-flag; close/reopen/relaunch; account A/B separation; master/global changes and return; foreground/background; navigation while callbacks pending; VoiceOver and larger text; ordinary Telegram switches. For the deadlock hypothesis, capture a main-thread sample or matching watchdog report showing notification → `refreshInheritance` → `reload` → `NSLock`, and compare the same write after removing the observer. Test the trigger while the controller is alive and while closed. A clean build or textual guard does not replace this gate.

## Completed checks and remaining uncertainty

Completed: 186/187 controller and shared-switch diffs; identical policy hashes; full persistence/flag scope; exact pinned Queue behavior; final-source SSignalKit dependency resolution; native switch, expandable switch, markdown/multiline text, component switch/action and real subtitle usages; observer/lifetime/thread/hit-target source inspection. No functional fix, successful compilation, device acceptance, notification timing measurement or exact reported termination cause is claimed.
