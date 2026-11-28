# Ghost policy integration contract

The payload is `scripts/settings2_payload/JerkgramGhostModePolicy.swift`. It imports Foundation only and is installed in TelegramCore. The companion `patches/settings2-ghost-runtime.patch` wires existing TelegramCore owners; materialized source remains read-only. The patch has its own SHA-256 owner manifest and requires the policy payload to be installed separately.

## Identity and storage

Use the authenticated account's **full** `account.peerId.toInt64()` and the destination's full `peerId.toInt64()`, retaining peer namespaces. Never use usernames, array indices, active-account globals, or the raw inner numeric peer id. Every method takes the account identity explicitly.

The policy uses existing `UserDefaults.standard`, with the existing account prefix `jerkgram.account.<accountPeerId>.setting.`. Nine child suffixes exactly match `GhostBaseKey`:

| Flag | Existing suffix |
| --- | --- |
| readMessages | jerkgram.GhostMode.ReadMessages |
| typingActions | jerkgram.GhostMode.TypingActions |
| recordingActions | jerkgram.GhostMode.HideRecording |
| uploadingActions | jerkgram.GhostMode.HideUploading |
| stickerActivity | jerkgram.GhostMode.HideStickerActivity |
| gameActivity | jerkgram.GhostMode.HideGameActivity |
| emojiActivity | jerkgram.GhostMode.HideEmojiActivity |
| presence | jerkgram.GhostMode.Presence |
| scheduledSend | jerkgram.GhostMode.ScheduledSend |

Two new suffixes in the same store are authorized additions: `jerkgram.GhostMode.Enabled` (master Bool), and `jerkgram.GhostMode.Exceptions` (property list dictionary of canonical decimal peer-id strings to dictionaries of flag raw keys and Bool values). No database or JSON store is introduced. Existing global compatibility projections are never read by this policy. Run the existing first-account migration before policy reload if legacy globals need migration.

Missing master means true to preserve previous child behavior. Missing children mean false. Master false makes every `shouldSuppress` return false, preserving every stored child and exception. A peer override true suppresses, false allows, and absent inherits the account child. Presence and scheduled send are account-global and ignore peer arguments; attempted peer updates to either are ignored. This policy does not introduce per-peer scheduling.

Invalid master/child/exception property list structure disables effective suppression for that account until corrected and reloaded/updated; missing data is not corruption. Canonical Int64 peer keys and known supported flag keys are required. Cached UI child values remain available for repair. This is an explicit false-on-invalid policy, and does not claim malformed storage provides privacy suppression.

## Public API

Production uses `JerkgramGhostModePolicy.shared` (one instance serializes storage and cache). The public initializer accepts a `UserDefaults` suite and cache limit for the native fixture; multiple policy instances must not independently write the same suite.

```swift
reload(accountPeerId: Int64)
retain(accountPeerId: Int64) -> JerkgramGhostModePolicy.Registration
shouldSuppress(accountPeerId: Int64, peerId: Int64? = nil, flag: JerkgramGhostFlag) -> Bool
masterEnabled(accountPeerId: Int64) -> Bool
configuredValue(accountPeerId: Int64, flag: JerkgramGhostFlag) -> Bool
peerOverrides(accountPeerId: Int64) -> [Int64: [JerkgramGhostFlag: JerkgramGhostPeerOverride]]
update(accountPeerId: Int64, masterEnabled: Bool? = nil,
       flags: [JerkgramGhostFlag: Bool] = [:],
       peerOverrides: [Int64: [JerkgramGhostFlag: JerkgramGhostPeerOverride]] = [:])
removePeerOverride(accountPeerId: Int64, peerId: Int64)
```

`JerkgramGhostPeerOverride` has `.inherit`, `.suppress`, `.allow`. Updates merge only supplied values for the supplied account. `.inherit` removes a flag; all seven inherits remove the peer entry. `removePeerOverride` removes one peer. No settings UI operation should rewrite global child projections as policy input. Existing compatibility writes may remain for other consumers during integration.

All methods use one NSLock. Update storage writes, readback, merge, and cache publication occur within it, so concurrent batches cannot lose each other's changes and readers cannot observe a half-published batch. This is in-process serialization, not a cross-process UserDefaults transaction. No observers or timers are installed.

Runtime queries and UI snapshots read cache only. Each live Account owns a Registration token, acquired before it creates consumers. Registration loads its scoped configuration and pins it until Account teardown has disposed its managed operations. Multiple contexts for the same account share a reference count. Live account snapshots are never evicted, including twelve or more simultaneously live accounts.

Inactive snapshots use least-recently-used eviction with a default total budget of 8 (configurable 4–16). Total configurations are bounded by `max(cacheLimit, distinctLiveAccountCount)`; releasing the last registration trims inactive entries immediately. Unknown/evicted unregistered accounts return false/empty without storage access. Reload after activation migration/projection and after archive/import or other external storage writes. Settings changes must call update rather than writing defaults behind the cache. The UI must call reload before its first snapshot. No detached registry accumulates logged-out IDs after final registration release.

## Runtime hooks and patch coverage

The runtime patch replaces each global read/activity gate with `shared.shouldSuppress(accountPeerId: owningAccount.peerId.toInt64(), peerId: targetPeerId.toInt64(), flag: ...)`. Surrounding guards, local read-state updates, secret-chat exceptions and network sync branches are unchanged. Existing immutable `AccountStateManager.accountPeerId` supplies the exact owner identity. Only `_internal_markMessageContentAsConsumedInteractively` gains an accountPeerId argument, passed by its sole TelegramEngineMessages caller.

The materialized baseline has **six** runtime `ReadMessages` literal owners (the seventh related owner is the activity runtime, not another read receipt owner):

| TelegramCore source | Target identity / integration requirement |
| --- | --- |
| TelegramEngine/Messages/ApplyMaxReadIndexInteractively.swift:115 | requested peerId, account from engine owner |
| State/SynchronizePeerReadState.swift:255 | operation peerId; preserve secret-chat bypass |
| State/ManagedSynchronizeConsumeMessageContentsOperations.swift:113 | operation peerId; preserve secret-chat bypass |
| State/ManagedSynchronizeViewStoriesOperations.swift:122 | operation peerId; preserve story operation semantics |
| TelegramEngine/Messages/MarkMessageContentAsConsumedInteractively.swift:41 | each consumed message.id.peerId; evaluate inside message scope |
| TelegramEngine/Messages/Stories.swift:2111 | story peerId and owning engine account |

The patch replaces Account.swift's six-global-flag activity cache with the policy and passes exact identities from both Account.updateLocalInputActivity (baseline line 1992) and ManagedLocalInputActivities.requestActivity (baseline line 145). acquireLocalInputActivity feeds that managed request path and has no separate baseline gate. Mappings remain typingText→typingActions, recordingVoice/recordingInstantVideo→recordingActions, file/photo/video/instant-video uploading→uploadingActions, choosingSticker→stickerActivity, playingGame→gameActivity, both emoji interactions→emojiActivity. Unrecognized kinds return false; cancellation and isPresent guards remain. invalidate() remains as an empty compatibility method for existing SettingsUI callers, since policy updates publish snapshots directly.

Presence and scheduled send have no peer overrides. Their existing global compatibility reads and timing mechanisms remain unchanged by this patch, as authorized for this stage. SettingsUI must project effective master-gated values for all nine globals while preserving raw scoped children. Scheduled send's shared-suite projection must also become false when master is off: the standalone gate ORs standard/shared values. This policy never reads those global projections.

Compatibility owners outside this patch: State/ManagedAccountPresence.swift, PendingMessages/StandaloneSendMessage.swift; TelegramUI ChatController, ChatControllerNode, ChatControllerForwardMessages, Chat/ChatControllerMediaRecording, VideoMessageCameraScreen, StoryItemSetContainerViewSendMessage; ShareController/ShareController.swift. They retain the existing active-account projection model. This patch does not claim independent background-account presence/scheduling evaluation.

The baseline standalone scheduler uses `Int32(Date().timeIntervalSince1970) + 12`, while the requirements describe 13 seconds. This payload changes neither delay nor media calculation. Preserve the existing scheduler mechanism; runtime owners must resolve/record this discrepancy before asserting the timing requirement passed.

SettingsUI `jerkgramActivateAccountSettings` should reload this policy after the existing account migration/projection finishes. UI master/child/exception batches must use the selected context account id. Archive/reset inventories need the two new scoped keys included when their owners integrate the policy; this payload deliberately does not edit those inventories.

## Native fixture and evidence

`python3 -m unittest discover -s tests -p test_settings2_ghost_native.py -v` compiles the actual payload with `xcrun swiftc -warnings-as-errors`, then executes `tests/settings2_ghost_native/main.swift`. The fixture covers A/B/C isolation, defaults, all nine keys, all seven exception flags, master preserving values, inheritance/removal, global flags, exact peer matching, reload, corruption, concurrent batches, inactive eviction/reload, twelve live registrations and duplicate-registration retention.

On this Linux workspace xcrun is unavailable: the runner explicitly reports **SKIP**, not a native pass. The runtime patch dry-runs successfully against the materialized source and preserves manifest owner hashes. Native compilation, runtime behavior and app build remain unverified. Run the same fixture and staged app checks on the designated Mac before declaring native verification complete.
