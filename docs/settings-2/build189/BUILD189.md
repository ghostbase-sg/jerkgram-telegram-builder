# Build189 Candidate — four final corrections

Baseline: owner reports physical-iPhone testing of Build188, with transparency/Keeper accepted and four remaining defects. Independently, GitHub run46571114636 is SUCCESS on remote fbfacce2c186f5854a9f274b7ba4cd635f1cb8c5. Local source equivalent a11d97ce074465c3c4d3028bc77ae132b2b9364a; doc-only starting HEAD f01cfdefe179f3eeade36ca64cee1f3c5a279cf3. Telegram13.2 pin24638bc69bd083981b178dd1e7f921eebbf7fc46. This remains1.2.1 Candidate/TEST, build189, not Stable.

## Preview composition check

Originals read with `git show PIN:path` in the source Git repository, not from its modified working tree:

- `submodules/TelegramUI/Components/Settings/QuickReactionSetupController/Sources/QuickReactionSetupController.swift`: entries and item factory: native SectionHeader -> ReactionChatPreviewItem(.glass) -> TextItem explanation; ItemListNodeState(.blocks); ItemListController.alwaysSynchronous.
- Adjacent `ReactionChatPreviewItem.swift`: actual node, full params, grouped neighbors, clipping/container, original corner image/frame and wallpaper layout. No new radii, dimensions, mask, renderer or width subtraction in189.
- `submodules/ItemListUI/Sources/ItemListControllerNode.swift`: original list side margins, grouped entry projection. Existing accepted `jerkgramUpdateRowCorners` calls existing `PresentationResourcesItemList.updateTranslucentRowCorners`.
- `submodules/TelegramPresentationData/Sources/Resources/PresentationResourcesItemList.swift`: existing accepted transparent corner-image metadata -> group clip. Frozen byte-for-byte, not changed in189.

Root input defect: both Jerkgram preview entry adapters in `SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift` discarded their passed ItemListPresentationData theme and fetched the raw global theme instead. The mask image therefore did not carry the matching transparent group contract. Both now pass the actual list theme through PresentationData.withUpdated(theme:). The original Quick Reaction container/factory/glass style/header/explanation/neighbor/params chain remains; its synchronous layout policy is supplied only to Messages and Send Style. This is an adapter correction, not a palette/transparency change.

Quote audit: actual `TelegramCore/Sources/PendingMessages/EnqueueMessage.swift:ghostBaseBuildPortableDeletedReply` transports author + source in a UTF-16 BlockQuote, then two newline characters and the reply. The demo used the same two paragraph terminators, leaving an explicit empty paragraph. Native rendering is owned by `TextFormat/Sources/StringWithAppliedEntities.swift` -> native TextNode/bubble text renderer.189 shortens only the demo separator to one paragraph boundary; same quote/entity range, no associated reply/server reference, no custom height. Real transport and nonportable ReplyMessageAttribute path are frozen. Source demonstrates removal of the extra paragraph; exact drawn geometry remains device verification.

## Ordinary-chat hold and compact history check

Working chat owners:

- `TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift`: mainContainerNode ContextControllerSourceNode, shouldBeginWithCustomActivationProcess -> gestureRecognized(.longTap) -> mainContainerNode.activated -> controllerInteraction.openMessageContextMenu; `hasMenuGesture` eligibility and actual containing node. Frozen.
- `TelegramUI/Sources/Chat/ChatControllerOpenMessageContextMenu.swift`: real chat menu presentation; `TelegramUI/Sources/ChatMessageContextControllerContentSource.swift:ChatMessageContextExtractedContentSource`: stableId lookup, take/put-back of the actual bubble, native transition-surface behavior. Frozen.
- `TelegramUI/Sources/ChatInterfaceStateContextMenus.swift`: existing Jerkgram history action and native icon `Chat/Context Menu/Copy`; real history loader/controller unchanged.
- `TelegramUI/Sources/SharedAccountContext.swift`: existing189 settings opt-in remains the188 callback path to the exact bubble node. No real-chat factory changes.

Source obstruction in188: the mask image node is inserted above wallpaper/container and uses the ordinary interactive ASDisplayNode view (`Display/Source/Nodes/ASImageNode.swift`), while the parent recognizer deliberately fails for the opt-in route. A touch on that covering sibling cannot reach the bubble's ContextGesture through ancestry.189 explicitly makes that decorative mask noninteractive and disables the stock reaction recognizer for opt-in samples, leaving the ordinary bubble's existing gesture owner active. Stock Quick Reaction defaults keep their recognizer. Actual touch receipt/recognition is not proved without an iPhone/simulator.

`TelegramUI/Sources/JerkgramSettingsPreviewContext.swift` now explicitly uses the ordinary-chat extracted-source contract, including centerVertically/keepDefaultContentTouches defaults and sourceTransitionSurface nil native fallback. Host adaptations: one stable-id-checked in-memory bubble replaces history enumeration; fresh settings viewport replaces chat viewport; no message DB subscription because samples are absent from Postbox. The nil transition-surface fallback exists in ordinary chat snapshot/overlay mode. This is not a Recent Actions owner. It builds one native ContextUI history action, retaining the actual chat history icon; dismissal completion then presents the existing sheet. No synthetic chat/controller/database entry is created.

`TelegramUI/Sources/JerkgramPreviewHistorySheet.swift` remains byte-identical188. It uses ChatRankInfoScreen's SheetComponent measured content/pan/close shell with two supplied native message versions, meaningful dates, no real history fetch/fullscreen chat. Reopen/cancel, lift/put-back and final sheet height need physical acceptance. No simulator/UI harness or Xcode is connected locally.

## Selective storage ownership and behavior

| Owner | Scope/adaptation |
| --- | --- |
| `TelegramUI/Components/StorageUsageScreen/Sources/StorageCategoriesComponent.swift`, `StorageCategoryItemCompoment.swift` | Existing native colored checks, row/button layout and selection animation, unchanged. Existing PieChartComponent tap/selection rendering unchanged. |
| `.../PieChartComponent.swift:JerkgramStorageOverviewComponent` | Uses native Category set, CategoryData.isSelected/sizeFraction, original toggle state change + spring, recomputed selected total/button enable. Only three local categories selectable. Other Data retains chart/accounting visibility but is not a deletion target. |
| `SettingsUI/Sources/Jerkgram/JerkgramStorageSettingsHeaderItem.swift` | Passes selected IDs through existing native component host; no additional scroll/list hierarchy. |
| `.../JerkgramDataAndBackupController.swift` | Native destructive confirmation names selected categories and irreversibility. Existing per-account operation lease excludes export/import/other cleanup. Selected immutable set goes to worker; finish always releases lease and refreshes actual file measurement. No selection -> no deletion. Forever is unrelated. |
| `JerkgramCore/Sources/JerkgramSelectiveCleanup.swift` | Explicit canonical partition; account-validated read/modify/replace under existing JSONL lock/index invalidation. Message deletion retains recovered-media-only records with stable saved message identity if media unselected. Media deletion strips pointers but preserves unselected text/profile data. No retention-policy changes. |
| `JerkgramCore/Sources/JerkgramStore.swift:withFlushedWrites` | Manual-only boundary on existing recorder queue: drains accepted writes or aborts on failed flush; deletion/retry cannot race a queued old capture. Reentrant safe. Ordinary append/lifecycle/retention paths unchanged. |
| `TelegramCore/Sources/JerkgramProfileObserver.swift:jerkgramClearLocalProfileHistory` | Existing exact Account session/archivePerform queue, bounded admission drain, session validation; no independent key/store/connection. |
| `.../JerkgramProfileHistoryStore.swift:clearHistory` | Existing live encrypted SQLite transaction removes events, presence, legacy snapshot copies/gaps and corresponding archive identities. Preserves account/schema/key/watch state; checkpoint/VACUUM through that connection, no unlink SQLite/WAL/SHM. Account-proven legacy defaults removed; persistent account-local marker prevents automatic migration from resurrecting old sources. Explicit archive import remains allowed. |
| `TelegramCore/Sources/PendingMessages/EnqueueMessage.swift:jerkgramWithRetainedMediaExclusiveAccess` | Existing native media owner queue serializes deletion with preservation. Its implementation/send/automatic cleanup unchanged. Only account mediaBox/ghostbase-deleted-media root is visited. Canonical media roots are accounts/<id>/media and recovered-media. No Telegram cache clear API. |
| `.../JerkgramLocalStorageMeasurement.swift` | Unchanged worker measures actual file byte counts, DB separately from WAL/SHM and auxiliary files; native dataSizeString formatter retained. It includes actual DB/watch/key/schema overhead after clearing; zero history does not mean zero-size database. |

Scope/safety limits: new observations after the deletion boundary may create new history. Unattributed/global legacy source files are preserved, not blindly deleted from a shared SQLite DB; account migration suppression isolates their old history. This is logical removal, not forensic secure erasure. Canonical commit precedes media unlink; failures leave a possible partial selected-category deletion and show failure/refreshed stats. Operations across SQLite/JSONL/files are not falsely called one atomic transaction. Unselected categories/accounts remain protected. Automatic cleanup configuration/code and backup formats unchanged; old/new explicit import remains supported.

## Verification and release gate

-18 frozen source owners: SHA256 manifest `frozen-source.json`; source guard `tests/check_settings2_build189.py`. Includes theme/transparency/row-corner mechanisms, Keeper, Ghost exceptions/policy, actual bubble/menu/history, native media/send path, retention, archive flow and measurement. PASS locally.
- Final frozen predecessor ->189 apply, second apply and exact byte comparison of every owner: PASS locally. Final reverse guard and source preflight also PASS. No historical patches rewritten.
- Existing visibility regressions:9PASS,1SKIP (Swift unavailable). Python compile/diff checks PASS.
- Actual pinned SQLCipher C compiled/executed locally on temporary files: new clear SQL, watch preservation, marker, WAL checkpoint/VACUUM and encryption-header check PASS. This does not execute Swift control flow.
- Added Swift `SelectiveCleanupTests`: all8 category combinations, account isolation, relaunch/repeat, media identities, symlink safety, recorder reentry; included in existing single native module run. Added actual SQLCipher Swift clear/reopen/scoped legacy/non-resurrection/archive-restore cases to existing ProfileArchiveTests. Pending macOS execution, not reported PASS locally.
- No iOS toolchain/simulator/device/UI traces available locally. No claim of successful press, pixels, animation, sheet interactions or real-device deletion. One combined189 Candidate build after final source review; no per-patch IPA, no Stable.

Physical acceptance matrix: Messages/Send Style margins vs adjacent groups, light/dark and effect OFF/ON; portable vs plain reply, no empty paragraph; hold edited message with History ON/OFF, native lift/cancel/restore, one action, compact original/edited dates/close/reopen. Storage: none/each/all selections, only test-account data, Forever, independent unselected categories/account B, relaunch, export/import, forced write failure. Transparency/Keeper are frozen accepted features, not reopened design tasks.

Final source projection: `artifacts/settings2-build188/settings2-build189-candidate/source`. The four published stages are native-preview, core, storage, candidate.18 frozen owners remain identical. Measurement completion discards stale pre-deletion results and coalesces one fresh measurement; no unbounded queue or timer.

## Publication — 2026-12-01

Local c1c0cf6cf2032c999b50ed36c6136a114c60852f -> remote10d0e10e4356eb2ca5bcf8786bd0d9af443825fb, exact tree7db60e9e8fd3fc14d4b537efebb141750c2308c4.25 unique blobs and5 trees verified (prior188 doc-only checkpoint plus four independent189 changes). Ref updated once from expected fbfacce2, no force and no per-patch IPA. Four remote implementation commits:223356e7eae4bd3d868323cbcd530a31ff1da0e2 / d4d0675b380f9ab4b3a8d888f23b4e73f5a4055f /30066a25f75fd5c0395b7057b074a134bfe1e792 /10d0e10e4356eb2ca5bcf8786bd0d9af443825fb.

One combined Candidate run46598534508/job142473617241: setup, checkout, Xcode27.1 and pinned source preparation PASS; combined native/app step in progress during initial observation. No189 Swift/full-app/IPA/device success asserted. TEST/RAW recovery preserved. Earlier188 run46571114636 independently success; owner's188 device report is distinct evidence. Private artifacts/memory/credentials not uploaded; Next refs untouched.

Deletion scope is the measured account-owned local archive. Unscoped legacy `jerkgram.EditHistory.<peer>.<namespace>.<message>` values and ordinary Postbox GhostBaseMessageAttribute history are not blindly erased by this canonical/archive cleanup. Real-chat history owners are frozen as required by the preview task; this is not a claim that every legacy history copy is removed. Extending deletion to those owners needs account-safe attribution and dedicated migration/permission tests, rather than deleting shared keys. Record this limitation in acceptance; do not call the storage task fully accepted on a green build alone.

Next: inspect run46598534508; fix actual errors if it fails, or verify189 TEST/RAW artifact metadata if successful. Physical preview/hold/sheet/selection acceptance remains open. Do not publish Stable.
