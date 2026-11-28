# Expanded archive — implemented source contract (2026-11-28)

Status: source candidate integrated into the single Settings2/Build185 chain; Swift/macOS, full-app and iPhone checks remain pending. Owner explicitly authorized media bytes and new Observer history in the existing archive.

## Format and limits

The same ZIP/file-picker flow exports schema3. The public importer dispatches schema2 to its existing compatibility path and schema3 to the expanded path. Older applications are not promised schema3 support.

Schema3 contains one exact Telegram account ID, the existing settings/retention/canonical-events payloads, a logical Observer inventory and hashed file descriptors. Native preserved files retain their actual `<peerRaw>_<namespace>_<messageId>/<resource>` layout. Explicit canonical-media references are included only under that account's `media/` or `recovered-media/` directories. References to events/index/settings/keys cannot become media destinations.

No Postbox database, SQLCipher database/WAL/SHM, `.tempkey`, keychain or authorization/session material is exported. ZIP JSON history is not encrypted by the current archive format.

The aggregate uncompressed budget is 2GiB including the manifest, with at most 65,536 entries; manifest <=4MiB, each basic JSON payload <=64MiB, and logical Observer pages <=256 records/4MiB. Larger canonical JSON histories fail explicitly; pagination of that older representation is a future extension. No truncation is reported as a complete export. Media hashing streams 1MiB chunks.

Bounded MiniZip extraction validates all entry types and paths before writing a fresh staging directory, rejects symlinks/special files/duplicates/ancestor collisions, bounds declared and actual streamed bytes, checks CRC and never overwrites a destination. Schema3 then validates the exact declared file set, streamed SHA256/size, account identity, page names/counts and typed settings before mutation. Legacy schema2 payload lengths are checked before loading JSON.

## Logical Observer history

Use the existing registered Account session and serial SQLCipher queue. Export/import never opens a parallel connection or exposes its key. The bounded admission FIFO is drained before a user-triggered archive operation; generation and exact Account identity are checked before commit.

All seven logical tables are represented with explicit columns: metadata (schema/account allowlist), watched, events, presence_events, presence_current, legacy_sources and gaps. SQL NULL, empty BLOB, missing fields, confirmed absence, source provenance, original timestamps, legacy ordinal/raw identities and presence until/activity survive transport.

Immutable archive-origin identities and local-ID mappings live in the existing encrypted database. Legacy source references are remapped; repeated import and re-export do not use destination sequence as identity or collapse legitimate equal observations. Existing destination watched/current state wins over older imported state. Imported rows never call the live observer functions or synthesize changes.

Observer import is one SQL transaction. Its wrapper accepts a synchronous `withOtherStoresExclusiveAccess` callback that executes the whole SQL transaction on its original session queue while native-media preservation/cleanup is paused. Retention is published before that queue resumes. No SQLite work is moved to the native-media queue.

## Failure and retry semantics — revised implementation decision

The initial internal plan assumed a destructive, all-store snapshot rollback and consequently required a startup journal/barrier. The approved requirements demand preservation of existing data on failure; they do not require erasing successfully imported history. Source inspection showed that restoring an old canonical snapshot after a restart could overwrite newly captured messages and would require additional hot-path/startup gates.

The implemented schema3 path is therefore **additive and retryable**:

- Canonical import warms its actual index, validates the entire incoming batch/account/schema/conflicts, then appends only new immutable identities. It does not replace the old history file with an archived snapshot.
- Media preflight compares existing destination size/hash. Different bytes reject the operation; equal bytes are duplicates. New bytes are copied to a private same-directory temporary file, then renamed. Existing files are never overwritten or removed on rollback.
- Observer records commit atomically in their existing SQL database.
- User-confirmed settings/retention apply after SQL success while native cleanup remains paused. Settings are account scoped; active runtime projection is refreshed only if that account is still active.
- An interrupted or failed attempt can leave successfully appended history/media. The error and confirmation explicitly explain this and tell the user to import the same archive again. Retry verifies identities and preserves messages captured since the previous attempt.

This is not a claim of one atomic commit across SQLite, JSONL, UserDefaults and files. There is no automatic restart replay, global startup block, capture hook or new backup database. SQL rolls back its own failed transaction; additive portions are deliberately retained. The native fixture injects failure after canonical append, accepts a new live event and retries to verify preservation/deduplication.

The existing SettingsUI account lease prevents overlapping import/export/manual cleanup. Operations own their staging directory and release/clean it on completion, cancellation or controller teardown; cleanup runs off main. Native queue pausing spans SQL commit and retention publication. The canonical global lock is held only for its own merge, never across large media copies.

## Verification boundaries

Exact source manifests and the combined successor chain check owned bytes, idempotence and reverse restoration. Actual pinned MiniZip C and SQLCipher SQL probes ran locally. Foundation/SQLCipher Swift fixtures and UIKit/Bazel compilation require the designated macOS runner and remain mandatory in the combined build. iPhone roundtrip, disk-full/process-kill behavior, rendered UI and account switching remain runtime acceptance checks; no local source gate establishes those outcomes.
