# Manual native preserved-media cleanup boundary

Prepared `settings2-manual-native-cleanup` as an exact one-owner successor to `settings2-native-media-retention`'s `TelegramCore/Sources/PendingMessages/EnqueueMessage.swift`. Isolated predecessor/successor copies are under `artifacts/settings2/manual-native-cleanup/{before,after}`. The actual source and root UI candidate were not edited.

## Integration API

`public func jerkgramCleanupPreservedNativeMedia(account: Account, configuration: JerkgramRetentionConfiguration) throws -> Int`

Call from the Data cleanup background worker after canonical cleanup, while retaining the existing SettingsUI `JerkgramLocalStorageOperations` account lease through both operations. Pass the same `context.account` and account configuration. The facade validates configuration account identity against `account.peerId` before touching files and derives MediaBox from that Account, so callers cannot combine an arbitrary account ID with another account's media root. It synchronously serializes enumeration/planning/removal with native preservation on the existing cache utility queue. It bypasses the automatic five-minute throttle, returns actual removed-file count, and throws removal failures so the UI can report a failed or partial cleanup. Automatic cleanup retains its throttle and best-effort behavior.

`public func jerkgramWithRetainedMediaExclusiveAccess<T>(_ body: () throws -> T) rethrows -> T`

Archive export/import should perform native file scans, staging, renames, commit, and rollback in this boundary while retaining the same SettingsUI account lease. The queue is global and serial already; this API introduces no new gate. It is reentrant when invoked on that queue, avoiding self-deadlock if a composed operation invokes manual cleanup. It runs synchronously and is for callers already on a background worker; it must not be called from the main UI thread.

`public func jerkgramWithRetainedMediaQueuePaused<T>(_ body: () throws -> T) rethrows -> T`

Archive SQL transactions must use this distinct boundary to preserve exact Observer session queue confinement. It enqueues an acquired/released semaphore barrier on the native queue, waits until earlier native work completes, executes the body on the original caller thread/session queue, and releases native work in `defer` after commit or rollback. If already on the native queue it invokes the body directly. The paused body must use direct filesystem operations; it must not call cleanup, ExclusiveAccess, QueuePaused recursively, or any other API dispatching to the paused native queue. The queue.sync ExclusiveAccess API remains appropriate for native-only scans/cleanup, not for wrapping Observer SQL.

Lock order is **SettingsUI account lease → canonical store / Observer exclusive boundary → native media queue**. Acquire store/Observer locks outside the native queue callback; never acquire them inside it. Native preserve/automatic cleanup must not call back into Observer/store while holding the native queue. Root and archive agent were informed of this integration order.

## Implementation and safety

The common cleanup helper reuses the shipping native retained-file planner with the passed configuration/account policy. Existing native folders encode `<fullPeerRaw>_<namespace>_<messageId>`; only regular files in recognized immediate child folders are eligible. Unknown layouts are preserved. The helper rejects symlink roots, symlink folders and symlink files rather than following them. Empty-directory pruning still uses the preexisting nonrecursive `rmdir` helper.

Both automatic and manual cleanup now use the same enumeration/planner/removal helper. Manual cleanup compares the passed configuration with the current stored configuration. If equal, it uses `nativeMediaAccountPolicy` just like automatic cleanup, preserving legacy custom duration/byte values. A deliberately different configuration snapshot uses its explicit account policy. Symlink entries explicitly invoke `skipDescendants()` before regular-file processing, including symlink folders. All selected deletions are attempted; the first removal error is propagated after other attempts and empty-directory pruning.

## Verification

`python3 -m unittest discover -s tests -p test_settings2_manual_native_cleanup.py -v`: two checks passed, native fixture explicitly **SKIP** because `swiftc` is unavailable. The facade check first failed against the unchanged predecessor. Exact predecessor, stage apply/output verification, no-write reapply, lossless reverse, and changed-parent refusal were checked in temporary copies.

The extracted native fixture compiles the production boundary, manual/helper methods, prune function, retention policies and actual planner with minimal Account/MediaBox doubles. It creates real filesystem fixtures to check account rejection before deletion, finite durations with explicit Forever, manual repeat without throttling, explicit finite chat duration under global Forever, preservation of unknown layouts/symlinks, nested access without deadlock, error propagation, concurrent queue serialization, Observer caller-session preservation, exclusion of queued native work during a paused transaction, and release after a thrown transaction. Debug and optimized execution are configured but **not executed here**. Native app integration/build/runtime acceptance remains pending.
