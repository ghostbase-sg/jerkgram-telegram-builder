# JG003: unofficial security warning profile material

Prepared against builder `dev/settings-2-13.2`, baseline `aaf28bd`, product 1.2.1 Build 184, Telegram 13.2 pin `24638bc69bd083981b178dd1e7f921eebbf7fc46`. The actual `../analytics-v3-source-13.2` tree was read only. All source edits are isolated in `artifacts/settings2/jg003/after`; `before` contains exact predecessor copies.

## Owner trace and root cause

- `PeerInfoProfileItems.swift:355–356` checks `CachedUserData.flags.unofficialSecurityRisk` and appends the existing compact `PeerInfoScreenInfoItem` to `.unofficial`. Its constructor omitted `usesContainerBackground`, whose default is false.
- `ListItems/PeerInfoScreenInfoItem.swift:76` builds `InfoListItem` with glass system style and decorations disabled. Its node update calls `setBackgroundOwnedByContainer(item.usesContainerBackground && item.ghostBaseContainerBackgroundEnabled)` after either creation or reuse (lines 106–108).
- The actual overlay owner is `ItemListUI/Sources/Items/ItemListInfoItem.swift`'s `InfoItemNode.backgroundNode`. Its existing `setBackgroundOwnedByContainer` changes only `isHidden`; its ordinary layout still computes the stock theme fill. The profile section's material is obscured when the warning's opt-in is false.
- `PeerInfoScreenItemSectionContainerNode.swift:49–64` owns the material used by the adjacent Jerkgram ID/DC/registration rows (`PeerInfoScreenLabeledValueItem` appended to `.peerInfo` by `PeerInfoProfileItems.swift:211–294`). In glass mode the section has white at alpha 0.18 in light appearance and black at alpha 0.26 in dark appearance. These are a tint over the existing profile background, with no new per-row blur. The settings-only Ghostbase alpha override does not apply to the profile warning or metadata section.
- The section sets each info item's `ghostBaseContainerBackgroundEnabled` from its current glass state on every update (lines 111–113), and applies the existing corner-filler suppression in glass mode. `PeerInfoScreen.swift:262–287` reconciles the profile background and all existing sections when visual settings change; regular section layout refreshes this state at line 5996. A reused warning therefore receives true → false → true updates through the existing gate.

Historical evidence: `patches/jg13-profile-cleanup.patch` introduced the opt-in, setter, and per-update gate, opting in the check-phone-number card while preserving other callers' default. That patch was ported in builder commit `e7bcb0d` (“Port accepted source-native feature chain to genuine Telegram 13.2”). The unofficial security warning remained on the default path. This is a missing call-site opt-in, rather than a new material or shared component defect.

## Minimal successor

`patches/jg003-warning-material.patch` adds only `usesContainerBackground: true` to the existing warning constructor. With transparency enabled, its own info fill is hidden and the same section material as metadata is visible. With transparency disabled, the AND gate is false and the existing stock `InfoItemNode` fill is visible again. Existing text, position, warning condition, layout, RTL behavior, and settings are unchanged. All other `PeerInfoScreenInfoItem` callers retain their existing opt-in/default values.

The SHA-256 manifest uses the existing `jg132_beta3_stages.py` format and API. It protects the four unchanged renderer/live-update dependency owners as parent hashes and changes only `PeerInfoProfileItems.swift`. Source after hash: `577ff9b4ab815cfb4ae604d0c202d98959d1512292fe241c18e478dee794496e`. Patch hash: `a49ca800b7f317b5d586260e18eb45c13194d6b3f8ed411ab2fd0f36d5223582`.

## Verification and limits

Run `python3 -m unittest discover -s tests -p test_settings2_jg003_warning_material.py -v` from the builder. Result: four checks passed; one native check explicitly skipped because `swiftc` is unavailable.

Checks establish the exact one-argument delta, exact-parent application, output verification, reapply without rewriting, lossless reverse restoration, refusal of an unknown changed owner, and refusal of changed protected material dependencies before mutation. The warning delta check first failed against the unchanged predecessor and then passed with the successor.

`tests/settings2_jg003_native/main.swift` is a native Swift regression fixture. The Python runner extracts the shipping setter, AND gate, section color branch, and per-update state propagation verbatim into UI test doubles. When Swift is available it executes in debug and optimized modes, reusing the same warning and nodes across on/off/on/off in both appearances, checking native fill restoration and unrelated info callers. Extraction checks passed here; native execution is **SKIP**, not a runtime pass.

Runtime acceptance is **PENDING** on an Apple build: inspect a qualifying user's warning alongside metadata in light/dark, transparency on/off, and live on→off→on without reopening; verify unchanged text/visibility/RTL and no added blur. No full build, simulator run, screenshot, recording, or visual completion claim was made.
