# Current candidate: Build187

See [Build187 evidence](build187/BUILD187.md). Current About logo retained by owner decision. Physical acceptance and general channel P0 remain open; Candidate/TEST, never Stable by CI alone.

# Settings2 / Build185 — current checkpoint, 2026-11-28

Builder branch: `dev/settings-2-13.2`; frozen predecessor `aaf28bd970718cbbff5dac997b2fb234b61aa4da` has the same tree as remote product `d5c7f6f3a67b7337a4e92ab7b0843e92afa90c2c`. Telegram13.2 pin remains `24638bc69bd083981b178dd1e7f921eebbf7fc46`. The actual materialized predecessor is read only.

## Implemented source candidate

- Native Settings2 UI, Ghost master/inline controls/exceptions, native message preview, storage diagram/cleanup adapters, About/donation and reversible debug hiding.
- JG001 independent selection forwarding/save capabilities, JG002 anonymous forwarding in both profile menu builders/all destination branches, JG003 existing warning container material.
- Account retention/media cleanup fixes and scoped compatibility preservation.
- Expanded schema3 backup in the existing picker/ZIP, old schema2 reading, logical Observer history, real retained media and typed Ghost settings. See archive-expansion-plan.md for format, bounds and failure semantics.
- Source-native patches are ordered in scripts/jerkgram_settings2_stages.py. Expanded source projection and reverse restoration of exact Analytics/Observer parents pass.
- No new startup/capture gates were introduced. The earlier destructive rollback/startup-journal proposal was superseded by additive retryable import. Successfully appended history/media survive partial failure; SQL remains atomic. User-confirmed settings apply after SQL success. This is explicitly not one atomic transaction across all stores.

## Verification and next action

Local targeted source gates pass with native Swift skips explicit. Actual pinned MiniZip C tests pass. The actual SQLCipher SQL probe is available through the tracked --sql-only runner; actual Swift/SQLCipher fixtures and full UIKit/Bazel compilation require macOS.

The single combined workflow is `.github/workflows/settings2-combined-ipa.yml`; use `[settings2-full-compile]` once after publishing the reviewed candidate. It runs focused actual native fixtures before the full app target and retains RAW recovery IPA even if packaging/verification fails. No repeated historical native suite replay.

Native fixtures include cold-index canonical merge, account/conflict validation, repeated import after new live capture, injected SQL/callback failure, real file hashing/path safety, and native queue pause/thread confinement. Root completed the remaining archive source after the helper agents hit their account usage limit; the earlier partial review caught/fixed the two required checkbox label arguments, but no complete independent final review is claimed.

One iPhone test pass is still required for rendered UI, JG001–003 matrices, account switching, archive roundtrip/force-close and performance. Do not claim device success from a green CI. General channel-opening P0 remains unproven; About navigation independence is not a complete resolver fix.

Authoritative isolated UI copies: artifacts/settings2/after. Expanded archive copies: artifacts/settings2/archive-expansion/after. Complete source candidate: artifacts/settings2/combined-build185-expanded. These artifact trees are local work products, not files to upload wholesale. Publish only guarded patches, scripts, fixtures and docs.

## Combined macOS continuation (2026-11-28)

Remote candidate `be3b43a3b84daa78ea48e8f11d9bf09ff5cfa389` / local `ea122a9` (same tree `07c2a103259ac3c0e9b78eeed71cce04ccf53d59`). Combined run: https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46126334282 .

Actual macOS execution in predecessor run46124949908 passed all focused Swift components, real MiniZip extraction and the actual SQLCipher Swift logical archive fixture (pagination, NULL semantics, account isolation, identities, repeated import and injected callback rollback). That run reached Bazel analysis and failed because SettingsUI contained shorthand and fully-qualified labels for the same StorageUsageScreen dependency. The new candidate removes the redundant label, retains the native existing dependency and passes reverse source-chain verification. No UIKit/full-app/device success is implied by these native results.

Earlier fixture-only failures are fixed: preserve the extracted Swift comment prefix; link macOS iconv; link SQLCipher CoreFoundation. Xcode version checks consume all output to avoid a broken-pipe crash from head.

Full compile and IPA are pending. Do not confuse prior native passes with full build or device success. Archive legacy custom numeric retention values across devices remain outside the verified native roundtrip matrix; current account retention and media policy tests pass.

Run46126334282 reached actual TelegramCore compilation and failed on JerkgramProfileObserver.swift:213 (`weak` nested capture versus implicit strong outer capture). The archive method now explicitly captures `[self]` in its already-strong outer operation; rescheduled drain remains weak. Existing account/generation guards and queue execution are unchanged. The early focused native runner now extracts this exact method and compiles with warnings as errors, exercising queue/drain ordering and account/gap rejection. Native results for this followup remain pending until macOS executes it.

Run46134212475 passed the newly extracted Observer archive method (warnings as errors), all focused native checks, the actual SQLCipher Swift fixture, and TelegramCore module compilation. It failed later in SettingsUI with three source causes: missing PresentationDataUtils import for the existing textAlertController(context:) overload; implicit strong outer item capture versus weak nested preview handler; and a private stored inHierarchy field colliding with ASDisplayNode's inherited property. The native layout patch now imports the existing dependency, explicitly captures item at the already-strong outer completion, and names its private visibility flag isHeaderInHierarchy. All compiler diagnostics in the completed job were inspected. Reverse source-chain verification passes; full UIKit compilation of this followup remains pending.

Run46146970519 compiled and linked SettingsUI successfully, then failed on PeerInfoSettingsItems.swift:296 because this separate Swift file lacked import SettingsUI for its public jerkgramResearchSettingsVisible flag. PeerInfoScreen already has the SettingsUI Bazel dependency and imports it in other files. The followup adds only the missing file-level import; the shared flag and debug visibility behavior are unchanged. Source-chain verification passes; app compilation is pending.

## Rejected Build185 continuation, 2026-11-29

Build185 workflow46154119779 succeeded, but the user rejected its visual result. The new source successor is settings2-build186-native-rework, Candidate186 with TEST artifact, no Stable label. Definitive implementation and acceptance matrix: rework/BUILD186.md. The prior pipeline remains frozen; no existing unique history was removed. Native compilation/CI for Candidate186 is the next gate. General channel-loading P0, missing original QR comparisons and actual rendered/device acceptance remain explicitly open.
