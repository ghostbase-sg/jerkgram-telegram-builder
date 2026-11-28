# JG-001 / JG-002 source audit

Baseline: materialized Build184 source `../analytics-v3-source-13.2`, official Telegram 13.2 pin `24638bc69bd083981b178dd1e7f921eebbf7fc46`. Source is read only; changes belong to isolated copies and exact-hash patches.

## JG-001 root cause

`ChatMessageSelectionInputPanelNode.swift` handlers `forwardButtonPressed`, `forwardWithoutAuthorButtonPressed`, and `shareButtonPressed` show the stock copy-protection tip immediately whenever `actions.isCopyProtected` is true. `ChatInterfaceStateContextMenus.swift::chatAvailableMessageActions` deliberately retains that aggregate raw truth for message flags, secret media, and peer CopyProtection/MyCopyProtection maps, even though its channel/group/user forward capability already honors the Jerkgram Enabled + ChatForward permission. Both forward buttons therefore stop before reaching `ChatControllerLoadDisplayNode.swift::forwardSelectedMessages`, which correctly carries `forwardOptionsState` into the existing forward executor.

Compared to the official pin, the ordinary forward/share toast guards are unchanged stock guards; the new anonymous button copied the same guard. This is incomplete integration of Jerkgram protected-content policy into selection, not a change to Telegram protection metadata or an enqueue failure. Multi-selection uses an intersection of per-message options and one aggregate protection flag, reproducing the failure for one or many selected messages.

Share availability additionally intersects `.forward` and `.externalShare`, coupling protected save/system share to ChatForward rather than its own ChatSave leaf. A new selection-only external-share capability must retain the structural forward checks while evaluating ChatSave independently. Raw protection metadata must remain intact. Secret chats/media, unavailable/expired/action messages, sending/failed messages, scheduled and paid-content exclusions remain guarded. The existing ephemeral forwardingDisabled guard remains stock.

Execution path: shareSelectedMessages fetches all selected IDs and calls makeShareScreen with immediateExternalShare=true. SharedAccountContext.makeShareScreen explicitly delegates this to makeShareController. Consequently the newer ShareScreenSendCoordinator.isRestricted protected-message check is not on this system export path and should not be modified. The legacy ShareController has no isCopyProtected predicate.

## JG-002 root cause

PeerInfoScreen.swift has two independent menu builders: openMessageContextMenu handles snippet/list (including Links); openMessageContextActions maps preview media actions (Media/Files/Music/Voice). Both insert only the official Forward item. Neither inserts the existing `strings.jerkgram.forwardWithoutAuthor` action. This is separate from the selection toast issue. Preserve their existing copy-protection, secret-chat and timeout guards and add the single existing localized action adjacent to Forward with the existing Forward icon.

PeerInfoScreenMessageActions.swift::forwardMessages has three destination branches. Multi-peer enqueue already consumes picker ForwardOptionsMessageAttribute; Saved Messages direct enqueue currently passes empty attributes; single destination stages a ChatInterfaceState draft with IDs only. A defaulted options argument must propagate hideNames through all three, including draft state, without changing existing callers. The existing account-scoped Messages.ForwardWithoutAuthor preference with legacy/default fallback must govern the added item. No save/copy items are requested.

## Verification limits

No iPhone/simulator or Swift compiler is available here. Native Swift behavior fixtures must report SKIP when Swift is absent. Exact stage apply/reapply/reverse/refusal checks and source checks are container verification only. Full single/multiple/album/offscreen/channel/private/ordinary/secret/paid/view-once and independent Enabled/ChatForward/ChatSave iPhone matrix remains open; no device closure is claimed.

## Captured source seams

Pre-change source locations: AccountContext.swift action OptionSet at 138–160; selection button handlers at 347–396 and share availability at 543; chatAvailableMessageActionsImpl raw protection at 2762–2767 and native capability branches at 2800–2923; PeerInfoScreen.swift profile insertion points at 1024–1034 and 1149–1159; PeerInfoScreenMessageActions.swift destination branches at 73, 98, 211, 238; SharedAccountContext.swift immediateExternalShare routing at 4981–4984.

Evidence obtained with git diff against the official pin: the selection forward/share stock guards are unchanged, anonymous selection duplicates them, and the profile forward executor has no existing anonymous-options extension. Exact captured owner and candidate output SHA-256 values are stored in each patch manifest. The stages have no overlapping owners; no sequential predecessor is necessary between these two candidates.
