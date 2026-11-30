# Build 188 — surfaces and archive import source-owner audit

Read-only investigation, 2026-11-30. No application code, build, archive contents, settings, or commits changed. Runtime/visual acceptance on iPhone was not performed. This document separates proved source regressions from hypotheses requiring a device trace.

## Evidence and provenance

- ORIGINAL means `git -C ../analytics-v3-source-13.2 show 24638bc69bd083981b178dd1e7f921eebbf7fc46:<path>`. The working files in that checkout contain Jerkgram modifications and are **not** original Telegram evidence.
- H186 means `artifacts/settings2-rework/build186-final-source/`; B187 means `artifacts/settings2-build187/final-source/`, relative to the analytics repository. These frozen trees contain changed files, not a complete independent Telegram source checkout. A supporting dependency absent from a frozen tree was read in the source checkout and compared with the pinned original when relevant; absence from the tree alone does not prove byte identity.
- Historical Jerkgram surface mechanism: H186 `submodules/TelegramPresentationData/Sources/PresentationTheme.swift`, `jerkgramSettingsSurfaceTheme`, and H186 `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift`, root scope/provider at lines 7067 onward. H186 is functional history, not the UI specification.
- Historical archive invocation: H186 `submodules/SettingsUI/Sources/Jerkgram/JerkgramArchiveFlowController.swift`, `jerkgramPresentArchiveImport` and `jerkgramPresentArchiveImportPicker`. Older `scripts/jerkgram_v12g_build118_data_ui1_payload/JerkgramArchiveFlowController.swift` also retains the direct native picker invocation; it is not an authority for newer expanded archive semantics.

All `submodules/...` paths below are repository-relative source paths. Explicit B187/H186 references identify frozen evidence; Display/root dependencies described as “existing” refer to the modified integration source, not the original pin.

## Surface ownership: root to final draw

### Functional state and existing backdrop owner

The Jerkgram state owner is B187 `SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift`: `GhostBaseKey.settingsTranslucency` (line 96), `GhostBaseSettingsState.settingsTranslucency`, `readStored(accountPeerId:allowLegacyFallback:)` (line 768), and the `.toggle` interface entry (line 2486). The existing toggle handler changes `updated.settingsTranslucency` (4074–4075). `jerkgramPersistChangedSettings` (588) writes both the scoped account key and the active compatibility projection before runtime publication. Its playback-key branch calls `GhostBaseGlassStyle.setProfilePlaybackSettings(... settingsTranslucencyEnabled: current.settingsTranslucency ...)` (648–665). Preserve this handler and account projection; a visual correction needs no new preference or observer.

Existing `Display/Source/GhostBaseGlass.swift` owns `JerkgramSettingsSurfacePolicy.active`: settings scope AND accepts surface AND master enabled/allowed AND translucency setting AND an actual backdrop. `GhostBaseGlassStyle` owns the visual revision/notification and accessibility/power policies. `JerkgramSettingsMaterialPolicy` supplies item alpha `.34` dark / `.26` light and card alpha `.60` dark / `.70` light.

Existing `TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift` owns the settings root (`PeerInfoScreenImpl.init`): `jerkgramTracksVisualSettings = true`, `jerkgramSettingsHasOwnBackdrop = isSettings`, `jerkgramSettingsScope = isSettings`, and a weak-root `jerkgramSettingsBackdropProvider` invoking `controllerNode.makeSettingsBackdropView(existing:)`. The node method requires `isSettings`, transparency allowance and existing `GhostBaseProfileGlassRuntime.loadSettings()`. It calls `ensureJerkgramBackground(settings:attachToRoot:false)`, refreshes the source's peer/avatar/theme using `allowInactiveSettingsExport:true`, then delegates to `GhostBaseProfileBackgroundView.makeSettingsBackdropView`.

`TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/GhostBaseProfileFullscreenBackground.swift` is the existing **Jerkgram implementation**, not Telegram-original glass. `GhostBaseProfileBackgroundView.makeSettingsBackdropView` (676) reuses `JerkgramSettingsBackdropView`; `updateSettingsBackdrop` (686) projects the existing image, blur effect/alpha, tint/alpha and optional shared playback session. The exported view (312) consists of `imageView`, `mirrorVideoView`, one `UIVisualEffectView`, and `tintView`, is noninteractive, and follows view bounds. `JerkgramSettingsPlaybackSession` supplies shared video output leases; replacing a view acquires the successor before releasing its predecessor. This is the historical mechanism to retain. Do not replace it with another renderer per screen.

### Scope and delivery to leaf controllers

Existing `Display/Source/ViewController.swift` (173–244) owns `jerkgramInheritSettingsSurface(from:)`, `jerkgramRefreshSettingsSurface`, `jerkgramSettingsSurfaceActive`, and `jerkgramSettingsStyleRevision`. Inheritance occurs only when the destination has unspecified scope, accepts it, and the source has settings scope. Refresh invokes the provider only for admitted descendants, inserts the backdrop at index zero, sizes it to bounds, calls the leaf's `jerkgramSettingsVisualStateUpdated`, then publishes the style revision. Disappearing controllers remove the exported backdrop; reappearance reconciles the latest revision. Hidden owners defer updates.

Both `ViewController.push` (728) and `present(_:in:with:...)` (742) propagate this scope; standalone presentable controllers are excluded from the latter. `Display/Source/Navigation/NavigationController.swift`, `setViewControllers` (1759 onward), also propagates from the previous/new root-tab controller. These are **modified original infrastructure**, not new original Telegram APIs.

Existing `ItemListUI/Sources/ItemListController.swift`, `loadDisplayNode` (348), combines normal state with the style revision. `ItemListControllerNode` maps each entry's presentation through `presentationData.theme.jerkgramSettingsSurfaceTheme(enabled: controller?.jerkgramSettingsSurfaceActive ?? false)` (450). That transformed `ItemListPresentationData` feeds `preparedItemListNodeEntryTransition` and each original item's `item(presentationData:arguments:)`. Original `ItemListControllerNode` then paints its own background, `listNode`, and left/right overlays from `theme.list.blocksBackgroundColor` or `.plainBackgroundColor` (original pin lines 971–979 and subsequent refresh branches). Group geometry, neighbor calculation, item masking and item insets remain owned by the original ItemList items, not by the backdrop provider.

This distinction matters: a semitransparent theme canvas can be painted on more than one nested original surface. “One canvas color” does not establish “one physical overlay.”

## Proved Build 187 canvas and text regression

Exact H186 → B187 delta is in `TelegramPresentationData/Sources/PresentationTheme.swift`, `jerkgramSettingsSurfaceTheme`, around 1695:

| Field | H186 | B187 |
| --- | --- | --- |
| List blocks/modal-blocks/plain/modal-plain page backgrounds | `.clear` | white or black `canvas`, alpha `.70` light / `.60` dark |
| List item secondary text | original theme value | primary text alpha `.94` |
| List placeholder | original theme value | primary text alpha `.82` |
| Section header and free text | original theme values | primary text alpha `.94` |
| Chat-list background | `.clear` | same canvas |
| Chat-list normal/pinned item fill | original fill multiplied by item alpha | pure white/black with item alpha |
| Chat-list date/message/section text | original native colors | title color alpha `.94` |
| Chat-list section header fill | original fill multiplied by item alpha | canvas |

List item white/black fills at item alpha and the transformed-theme cache already existed in H186. B187's new `.withUpdated` convenience on `PresentationThemeChatList` is not itself the visual defect; its chosen overrides are.

The first changed input is the theme projection, not avatar loading, video readiness, or the native group's corner geometry. It deterministically mutes the existing backdrop and erases native hierarchy/accent distinctions in secondary text. It applies to all ItemList leaves and scoped selectors consuming the projected theme, so per-screen patches would treat symptoms.

Minimal justified correction: restore the historical clear page fills, native secondary/placeholder/header/free-text and chat-list text colors, and historical native chat-list fills in this **single opt-in projection**. Retain the backdrop owner, item alpha policy, revision lifecycle, original list layout, and the B187 selector propagation repairs. Do not globally modify base theme constructors. This restores the existing mechanism while keeping original Telegram colors; device comparison must still establish the required contrast across the source image/video and light/dark modes. Do not claim this source change alone proves visual acceptance.

## Contact/chat selectors, search, tokens and navigation

Original owners are verified at the pin: `TelegramUI/Sources/ContactMultiselectionController.swift`, `ContactMultiselectionControllerNode.swift`, `TelegramUI/Components/PeerSelectionController/Sources/{PeerSelectionController,PeerSelectionControllerNode}.swift`; contact/chat lists and search content are their existing dependencies. Reuse the whole original mode/filter/selection/layout chain. B187 modifications add theme delivery; they do not make these files pristine originals.

| Area | Concrete rendering/creation owner and data route | B187 status / smallest action |
| --- | --- | --- |
| Contact multiselection | `ContactMultiselectionController` stores `jerkgramBasePresentationData`, projects on source presentation changes and `jerkgramSettingsVisualStateUpdated` (237); `jerkgramSurfacePresentationData` feeds `ContactMultiselectionControllerNode` at `loadDisplayNode` (348). | Keep the owner feed. Original pin passes `params.updatedPresentationData` directly; B187 deliberately supplies the scoped projected feed. OFF sends base theme. |
| Contact list | Node creates `ContactListNode(... updatedPresentationData:...)` for the native presentation/mode. `ContactListUI/Sources/ContactListNode.swift` paints blocks or chat-list background at 1277 / 2084 and builds original peer rows/indexes. | Shared feed updates native list and peer rows. Restore theme input colors, not list layout. |
| Chat-selection mode | `ContactMultiselectionControllerNode` creates `ChatListNode(... theme:self.presentationData.theme ...)` (193); `updatePresentationData` (461) calls its native `updateThemeAndStrings`. | Keep B187 explicit update: this child has no separate presentation subscription in that creation path. |
| Contact search results | Token text activates native `ContactListNode` search presentation (399); same projected feed reaches it; result background explicitly uses projected `chatList.backgroundColor` (420). | Keep native query/results/filter behavior. Canvas correction applies here too. |
| Selected peers/tokens | Node creates imported module `EditableTokenListNode` (285). Its actual source is `TelegramUI/Components/Chat/EditableTokenListNode/Sources/EditableTokenListNode.swift`; do not confuse `Components/TokenListTextField`'s unrelated same-named internal class. `TokenNode` owns chip text, check colors and native glass panel; native layout calls `GlassBackgroundView.update(... tintColor:.panel ...)`. | B187 `updateTheme` (315) updates text field/keyboard/placeholder and rebuilds decorative token nodes using saved layout while preserving controller selected ids/text. Keep it for live theme changes; no new token UI. |
| Peer/chat picker | `PeerSelectionControllerImpl` projects base data on source updates and scoped revision (267); updates navigation, `NavigationBarSearchContentNode`, and `PeerSelectionControllerNode`. | Keep projection at owner. Original creation parameters/filter/forum behavior must be retained. |
| Peer-picker search | `PeerSelectionControllerNode.presentationData.didSet` publishes `presentationDataPromise` (100); `updatedPresentationData` getter (119) returns current data + this promise. `updatePresentationData` (901) refreshes `mainContainerNode`. `activateSearch` creates `SearchDisplayController` with `ChatListSearchContainerNode` (1419) or `ContactsSearchContainerNode` (1549), each receiving that same projected feed. | The search feed is **not** a raw global-theme escape. Preserve it. `updateThemeAndStrings` updates already-open search display too. |
| Search content fills | `ContactListUI/Sources/ContactsSearchContainerNode.swift` uses `list.plainBackgroundColor` for content/list (299–303 and 664–665), native `freeTextColor` for no-results text; chat search uses native chat-list rows. `SearchUI/Sources/SearchDisplayController.swift` uses chat-list canvas unless `hasBackground == false`. | Restoring clear canvas removes repeated overlays; keep original content grouping/query lifecycle. |
| Navigation and search field | Original `Display/Source/NavigationBar.swift`, `SearchUI/Sources/NavigationBarSearchContentNode.swift`, `SearchDisplayController`, native `NavigationBarPresentationData`, and `rootController.navigationBar/navigationSearchBar` own fills, separator, title/control/placeholder colors. | B187 projection leaves `rootController` unchanged, and controllers update their navigation with that data. Do not tint the bar or search field manually. Token panel's own native glass is a separate original component and must remain. |

### OFF and ordinary Telegram scope

`jerkgramSettingsSurfaceTheme(enabled:false)` returns the identical base theme object; the method also refuses transformation when transparency is disallowed. Admission requires master enabled, settings translucency enabled and real backdrop. OFF must hide/remove descendant exported backdrop and send the base presentation through all feeds above. No transformed color is to be written into the global current presentation data.

Existing `ChatControllerImpl` explicitly returns `false` from `jerkgramAcceptsSettingsSurface` (`TelegramUI/Sources/ChatController.swift:249`). Existing `PeerInfoScreenImpl` also refuses inherited surfaces (`PeerInfoScreen.swift:6856`); its settings root owns its independent backdrop and explicit scope. Ordinary profile/chat screens therefore retain their own owners. Default non-settings controllers have no true settings scope. These are source gates, not proof that every possible modal stays unchanged. In particular the default `ViewController` accepts scope, and native file-picker LegacyController does not override it: the host can inherit a settings backdrop. This is relevant to the blank-screen symptom below. Device checks must include opening real chats/profiles from a selector, ordinary global selectors/search outside settings, and system overlays. No global navigation/search styling change is justified by the audit.

## Archive import: exact owners and native lifecycle

The active entry is B187 `SettingsUI/Sources/Jerkgram/JerkgramDataAndBackupController.swift:258`, action `"import"` → `jerkgramPresentArchiveImport(context:controller:)`. Its existing action target is the presenter; no new controller is needed.

Full opening chain:

1. B187 `JerkgramArchiveFlowController.swift:423` obtains base current presentation data; private `jerkgramArchiveImportFilePicker` (402) inserts `ObjectIdentifier(controller)` into `jerkgramArchiveImportPickerOwners`, then calls native `legacyICloudFilePicker(theme:mode:.import, documentTypes:["public.zip-archive","public.data"], completionAfterDismissal:true, completion:...)`.
2. The archive controller presents the returned wrapper with `controller.present(picker, in:.window(.root), with:nil)` (580). Existing `Display.ViewController.present` can inherit settings scope/backdrop to that wrapper, then routes to the existing window presentation context.
3. Original `LegacyMediaPickerUI/Sources/LegacyICloudFilePicker.swift` creates `LegacyICloudFileController(presentation:.modal(animateIn:true))`, binds `DocumentPickerHostViewController` whose view draws nothing, and creates `DocumentPickerViewController:UIDocumentPickerViewController(forOpeningContentTypes:asCopy:true)`. Original delegate, multiselection, dark-theme and popover anchoring remain owners.
4. Original `LegacyUI/Sources/LegacyController.swift`, `viewDidAppear(animated:completion:)` (676), runs `controllerNode.animateModalIn`, then invokes `presentationCompleted`.
5. The picker factory's `presentationCompleted` obtains `legacyController.view.window`, anchors the popover, and calls `window.rootViewController?.present(controller, animated:true)`. It clears the closure and calls `pickerPresentationRequested`. The system Files controller is a UIKit presentation above the Telegram host; the host is not the file browser.
6. `LegacyICloudFileController` delegates results/cancel through `DocumentPickerPresentation.finish()`, which is once-only. Its host/lost-picker machinery is pinned-original behavior. This machinery must not be replaced with another host or artificial delay.

H186 directly invokes that same factory with the same mode, UTIs, base theme and root presentation. B187 adds the per-presenter gate plus opt-in callback timing; it does **not** change the first-open UIKit creation/presentation sequence. The older native invocation in the pin's `SettingsUI/Sources/Themes/EditThemeController.swift` is another real original user of `.import`, with its existing completion behavior.

### Native dismissal owner, including the proxy

Original `LegacyController.dismiss(completion:)` (749) animates the wrapper out then invokes `presentingViewController?.dismiss(animated:false,completion:completion)`. This is not simply a UIKit host-parent assumption: `Display/Source/PresentationContext.swift:210` installs `navigation_setDismiss`, implemented in `UIKitRuntimeUtils/Source/UIKitRuntimeUtils/UIViewController+Navigation.m:777`. `UIViewControllerPresentingProxy.dismissViewControllerAnimated:completion:` (24) invokes the supplied removal closure and then completion. `PresentationContext.dismiss` (255) performs `viewWillDisappear`, removes the view, and performs `viewDidDisappear`. The standard context therefore does support the completion barrier. Claiming that the native wrapper always loses completion would be incorrect.

Original selection completion requests wrapper dismissal and immediately forwards URLs; `dismissed:` originally executes at dismissal request time. B187 adds `pendingURLs`, `dismissalStarted`, `dismissalFinished`, `resultDelivered`; it waits for UIKit dismissal or its current transition coordinator, then the wrapper removal completion, and only then calls the archive result. That addresses a **possible post-selection confirmation-vs-dismissal race**. It is not evidence explaining a blank browser before selection.

### Proved B187 lifecycle defect and blank-screen uncertainty

Pinned-original `LegacyMediaPickerUI/Sources/DocumentPickerPresentation.swift` explicitly documents that `didPick` can report **after** `pickerDidDisappear`; disappearance therefore does not by itself mean cancellation. The native `pickerDidDisappear` merely prevents lost-picker recovery from treating a completed presentation as lost.

B187 `LegacyICloudFilePicker.swift`, `controller.didDisappear`, instead creates `pendingURLs = []` when no delegate has yet arrived and starts dismissal. When `deliverResult` runs before a late delegate, it permanently delivers cancellation and clears the archive owner gate. The later actual URLs cannot be delivered because `resultDelivered` is already true. This is a concrete contract mismatch. Whether the delegate arrives before the wrapper's animation completion on a particular device is unverified; the original code deliberately permits the opposite ordering.

Smallest justified lifecycle correction must keep native delegate/lost-picker `finish` as the result owner: do not manufacture cancellation from `didDisappear` while a native delegate may still arrive. Preserve a real dismissal barrier only with event-order coverage and once-only result delivery. An isolated restoration of the historical direct archive invocation/native factory is a useful diagnostic baseline, but it must not be called a verified blank-screen fix. Blanket removal of all B187 lifecycle changes without checking confirmation timing is equally unsupported.

The observed **empty blurred first-open screen is not root-caused by the available runtime evidence**. Static sources establish a specific existing failure route: `DocumentPickerPresentation` documents UIKit delaying remote Files presentation, a Face ID protected Files app making the scene inactive, and `AppLock` dismissing the root UIKit presentation while that delay is active. The transparent native host can remain with no browser above it; inherited Jerkgram backdrop makes that host appear as a blank blur. Native `isLost`, timeout/scene-activation/touch recovery already exist to dismiss it. Other possibilities include a root already presenting a modal, or no attached window at `presentationCompleted`. These are hypotheses, not observed facts. The original recovery delay is existing platform-handling code; adding another arbitrary delay is unjustified.

To establish the actual cause, collect one failing device trace at these boundaries: archive action + presenter/window identity; wrapper `viewWillAppear`/`presentationCompleted`; root's existing `presentedViewController`; document picker's `presentingViewController` and window after request; scene active/inactive and AppLock dismissal; `DocumentPickerPresentation.isLost/finish`; delegate/disappearance order; UIKit/wrapper dismissal completions and owner-set removal. Observe whether blank appears before or after any native result. This trace distinguishes lost presentation from callback ordering and stale busy state. No screenshot, compiler success or source invariant test can establish those runtime facts.

If the trace proves only the system host is inheriting unintended settings scenery, an explicit local scope stop on the returned import wrapper is a narrowly scoped presentation correction; it must not be presented as the fix for a missing UIKit browser. If it proves a lost native presentation, use the original native lost-picker handling and repair the evidenced boundary. Do not change global LegacyController presentation or add controllers speculatively.

## Archive data owners to preserve verbatim

All UI work stops at the existing result closure. B187 `JerkgramArchiveFlowController.swift:433` creates the operation/work directory, obtains security-scoped access, then moves ZIP enumeration/extraction and validation onto `Queue.concurrentDefaultQueue`. Preserve `JerkgramExtractBoundedZip`, `JerkgramArchiveV2.maximumUncompressedBytes`, entry limit 65536, manifest size bound 4 MiB, schema dispatch, account match, SHA/file/path checks, and error/confirmation handlers.

Preserve `jerkgramImportExpandedArchive` (1009), profile-history `jerkgramProfileHistoryArchiveImport`, media owned-path checks, atomic replacement, transaction/retry/deduplication behavior, settings import and subsequent effective-state refresh. `JerkgramArchiveV2.swift` and `JerkgramArchiveTransaction.swift` under `JerkgramCore/Sources` remain functional data owners. Keep the obsolete/private alternative picker audited as well: B187 `jerkgramPresentArchiveImportPicker` (583) shares the helper, but is not the active row entry. Fixing only that method would miss the actual user path.

H186→B187 archive-controller diff contains the new helper and replacements of its two direct factory invocations; the validation/restoration bodies themselves are unchanged in that diff. Preserve newer expanded archive/profile history support; reverting the whole file to an older historical build would lose it. No archive format, retention/cleanup scope, profile history or existing user data change is authorized by a presentation repair.

## Acceptance gates left open

- Surfaces: identical Telegram/Jerkgram light and dark themes, translucency ON/OFF, Reduce Transparency, scrolled group gaps/corners and secondary/header/value text on bright/dark avatar areas; contacts, chats, token selection, active query/results/no-results, navigation and reopen; ordinary selectors/chats/profiles outside settings unchanged.
- Import: first open, cancel, interactive/system close, repeat open, rapid taps, foreground/background and Files authentication, choose valid file, fast invalid file, late delegate ordering, and successful completion. Confirmation must appear only after both presentation layers leave, and every terminal native outcome must release the per-presenter gate exactly once.
- Data: v2/v3 fixture validation and restoration, account isolation, bounded/corrupt input, profile-history retention, merge/retry/rollback and no modification of preexisting archives.

These gates are NOT RUN. This audit justifies a centralized surface projection correction, preserving existing selector propagation, and a focused picker lifecycle investigation/correction. It does not claim a proven runtime remedy for the reported blank screen.

## Follow-up checkpoint — smallest import correction and executable evidence

This section is a further read-only proposal requested after the root reported Stage A native checks and the Stage B theme-projection restoration. Those runs were not independently executed by this investigator. No implementation or test files are added here.

### Minimal outcome correction, preserving the original state machine

The first change to evaluate is deletion of **only** B187's `if completionAfterDismissal && pendingURLs == nil { pendingURLs = [] }` block in `controller.didDisappear`. Leave `legacyController?.pickerDidDisappear()` and `dismissImpl?()` intact. Do not modify `DocumentPickerPresentation`, its 4-second lost-presentation policy, native `finish`, delegates, or the opening/presentation chain.

Why the remaining B187 barrier suffices for a late real result:

1. Disappearance records native `didDisappear`, then requests existing wrapper dismissal, without claiming an outcome.
2. If the real delegate arrives before wrapper dismissal finishes, the existing native `finish()` authorizes it once; the factory stores its actual URLs in `pendingURLs`, and `deliverResult` waits for `dismissalFinished`.
3. If wrapper dismissal finishes first, `deliverResult` does nothing because `pendingURLs` remains nil. A later delegate stores actual URLs, calls `dismissImpl`, reaches the existing `dismissalStarted` branch, and now delivers the real result because dismissal has finished. No second animation or timer is necessary.
4. Real cancellation is still `documentPickerWasCancelled` → `finish(urls:[])`. Empty URLs remain a native result, not a guess based on disappearance. Lost-before-appearance cancellation continues to use original `cancelIfPickerLost` → `finish(urls:[])`.

There is a separate busy-gate lifetime issue: if a host genuinely disappears without any delegate result, preserving native unknown-result semantics must not leave `jerkgramArchiveImportPickerOwners` locked indefinitely. The existing opt-in `dismissed:` callback is already invoked after wrapper removal, so the local archive helper can release its presentation gate there **instead of** in the outcome callback. Remove the existing cleanup from the result callback if moving it: a late result from an old picker must not remove the same presenter's gate belonging to a newly opened picker. The factory's `dismissalStarted` guard gives one wrapper dismissal and therefore one `dismissed` event in the opt-in path. This is callback wiring to the existing host lifecycle, not a new state model. Validate the reentrant/late-result case below before adopting it. If choosing to retain result-owned cleanup instead, explicitly retain the no-result reopen limitation; do not synthesize a cancel to conceal it.

`dismissed:` and result have different meanings. Releasing the presentation gate must not start import, show a confirmation, or call the result callback. Only genuine delegate/lost-picker terminal results enter archive validation. Opening a new picker while an old, now-dismissed picker has a delayed delegate is possible; late-result tests must show that the old cleanup cannot unlock the new presentation and that a stale host is not mistaken for the current one. Device acceptance must additionally inspect whether such a late native result can conflict with a newly opened modal.

### Exclude the transparent system host locally

The safe existing scope boundary is `jerkgramArchiveImportFilePicker` in the **Jerkgram** archive controller. Store the factory return value in a local `picker`, set `picker.jerkgramSettingsScope = false`, then return it. Do this before either existing archive call site presents it. The explicit false makes `jerkgramInheritSettingsSurface(from:)` decline inheritance, since that method only admits destinations with nil scope. At this point the wrapper has not appeared, acquired a backdrop or entered the settings scope, so there is no stale material to remove and no new observer required.

This affects the one helper shared by the two archive import entries, leaves export and every other native Files consumer untouched, and leaves the factory/UIDocumentPicker/LegacyController presentation untouched. Do not set a global `LegacyController.jerkgramAcceptsSettingsSurface` override or alter generic `ViewController.present`.

It addresses a **proved scope contamination**: a host intended to draw nothing currently accepts the settings background and can paint a full-window blank blur. It does not make Files appear when UIKit presentation fails; without Files it remains an empty transparent host until the original native recovery acts. Therefore report this as restoring the original host's transparent content, not as proving that the user's missing-browser failure is fixed. A source check can verify the boundary and untouched native opening chain; only a failing-device trace can establish the browser cause.

### Original native executable tests already exist

The actual source includes `submodules/LegacyMediaPickerUI/Tests/DocumentPickerPresentationTests.swift`, importing UIKit/XCTest and `@testable import LegacyMediaPickerUI`. It tests: no loss before request, UIKit's legitimate pre-presentation wait, loss after the native limit, released-picker loss, `testNotLostOnceDisappeared`, completed state, and `testFinishesOnlyOnce`. `testNotLostOnceDisappeared` expressly retains the native picker with `withExtendedLifetime`, calls `pickerDidDisappear`, advances time, asserts no loss, then successfully calls `finish`. This is executable original evidence for the late-delegate contract, not just a comment.

The existing `LegacyMediaPickerUI/BUILD` supplies `LegacyMediaPickerUITests`, `LegacyMediaPickerUITestsLib`, and a pinned `ios_test_runner` (iPhone 17 / iOS 26.5 in the inspected checkout). A matching simulator/runtime and real Bazel target dependencies are required; do not silently run a different simulator or infer runtime availability. Its tests deliberately avoid putting `UIWindow` on screen in the hostless process because doing so traps at exit. This target verifies native state policy, not Files' remote UI.

### Focused source-executable fixture specification

For the existing macOS verification route, compile the **actual** `DocumentPickerPresentation` class body from the selected source (record source hash and original pin), preserving all logic verbatim. Imports can be stripped only to replace the unavailable UIKit/QuartzCore types with small test facades: a retained/weak `UIViewController` carrying `presentingViewController` and `viewIfLoaded?.window`, plus injected `now`. These facades supply external facts; they must not reimplement `isLost` or `finish`. Keep `withExtendedLifetime` to avoid optimized-build premature release changing a test's meaning. This is a native Swift executable using production state logic; call it a facade-level state test, not a UIKit/device test.

For the opt-in barrier, execute the real production closure statements in the factory: its pending/result flags, `deliverResult`, `LegacyICloudFileController` completion closure, document-picker disappearance closure, and `dismissImpl`. Prefer compiling the complete factory against minimal declared dependency facades, so callback extraction cannot omit a relevant branch. If extraction is used, extract the exact closure bodies from source with fail-closed unique delimiters, record their hashes, and retain a source-structure assertion that the tested closures are the ones installed on the returned factory object. Do not write a second state machine that merely resembles the intended implementation. A hand-written reproduction cannot demonstrate that the production closure was fixed.

External facade controls should expose UIKit dismissal requested/completed, transition-coordinator completion, native wrapper dismissal requested/completed, the true native delegate `finish`, and observed `dismissed`/result calls. Assertions inspect event order, exact URL arrays, number of animations/results, and the actual helper gate. A fake event completing twice must not be confused with the real UIKit API contract; test duplicate **requests** separately.

| Native event sequence | Required observable result |
| --- | --- |
| Disappear → wrapper completion → real file delegate | No empty result; one actual URL result after wrapper completion. This must fail against B187 synthesis and pass against the deletion. |
| Disappear → real file delegate → wrapper completion | Zero results before completion, then one actual URL result; one wrapper dismissal. |
| Real file delegate → UIKit completion → wrapper completion | No result until both layers finish, then one actual URL result. |
| Real cancel delegate → UIKit/wrapper finish | One empty URL result, only after the barrier; gate clears. |
| Cancel delegate and disappearance both request dismissal | One dismissal chain and one empty result; native `finish` refuses a repeated delegate. |
| UIKit already being dismissed, active transition coordinator | Await that coordinator, then wrapper completion, then deliver exactly once. |
| Native lost-before-appearance path → `finish([])` | Existing state says lost; one genuine empty result and gate cleanup. |
| Disappear without delegate | No invented outcome. Wrapper is removed; presentation gate releases if moved to `dismissed`; later native result remains deliverable. |
| Cancel/finish → open again using same presenter | Second factory invocation succeeds; rapid second tap while first host remains is refused. |
| First wrapper finishes without result → second opens → late first result | First result may deliver once; its outcome callback does not remove second's gate. A rapid third opening while second remains must still be refused. |
| Completion callback opens another import | Cleanup precedes callback; reentrant open succeeds without an old callback clearing the new gate. |
| Wrapper preset `jerkgramSettingsScope=false` → settings presenter attempts inheritance | Scope remains false, no backdrop provider/admission; native factory opening parameters/closure are unchanged. |
| Default opt-in flag false | Preserve original callback timing and export behavior; changes remain isolated to archive opt-in. |

The first row is the required red/green regression. Native `DocumentPickerPresentation` tests should run unchanged alongside the barrier fixtures, so a passing fix cannot rely on editing the original `didDisappear`/`finish` contract. The ON/OFF host scope assertion is an integration check against existing `jerkgramInheritSettingsSurface`, not a global style refactor. None of these fixtures have been implemented or run in this read-only follow-up.
