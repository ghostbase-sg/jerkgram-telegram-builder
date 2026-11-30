# Build 188 checkpoint C — preview layout restoration

## Scope and verification

Base: `artifacts/settings2-build188/settings2-build188-surface-recovery/source`. Isolated result: `artifacts/settings2-build188/preview-layout/slim-after` (identical three-file mirror also at `after`). Exactly three existing source files changed; `changed-files.json` records SHA-256 before/after and `preview-layout.patch` contains the complete diff. Symlink-aware comparison checked **38,100 other files** unchanged. Initial verification used a resolved copy of the sparse base. Both delivery directories now contain only the three changed regular files, preserving relative paths; all unchanged copied files were removed after verification. No symlink target was edited. No commit, build, publication or external preview owner change occurred.

Source checks passed: no custom width-shrink/extra x-offset identifiers remain; both native create and update receive native previous/next descriptors; reaction gestures/animation and settings history route match baseline; portable transport and plain reply association branches match baseline; send-style entity/version selection matches baseline. See `source-checks.json`. Swift compiler is unavailable here, so this is source verification only.

## Original comparison

Original was read with `git show 24638bc69bd083981b178dd1e7f921eebbf7fc46:<path>` in `../analytics-v3-source-13.2`.

- `ReactionChatPreviewItem.swift` owns original full-width child params, grouped list insets, clipping at x=0, native background/corner mask insets, measured content size and wallpaper sampling. Removed the adapter's max(16,inset) width subtraction/zeroed child insets and extra clipping/mask offset. The resulting seven central geometry expressions were checked identical to the pinned original; see `original-geometry-check.json`.
- Kept original 16 + native child heights + 16 measured wrapper, original corner masks/stripes, `.pi` message container transform, native wallpaper construction/display mode, and native frame update contract. No fixed bubble dimensions or extra animations introduced.
- Original `ThemePreviewControllerNode.swift:647–674` and `PeerNameColorChatPreviewItem.swift:239–269` provide descriptors from adjacent native preview items. Adapter now first creates all individual preview items in its existing reversed display order, then passes previous/next descriptor to **both** child creation and child update. It does not turn multiple conversation messages into a grouped factory call.
- Preserved callback-based child collection. Every child applies native layout before collection; outer preview height waits for all. Actual `Queue.mainQueue().async` is inline when already on main, consistent with ListItemComponentAdaptor; no always-asynchronous delivery or associated bug cause is claimed. The barrier handles both inline and deferred callbacks.

## Default and functional preservation

Stock Quick Reaction passes `previewMessages == nil`. Previously its conditional shrink function returned the original params and its extra offset was zero; restored direct params/x=0 produce the same stock geometry. Its double-tap recognizer, reaction selection/effect loading and animation code are unchanged. No new default behavior or animation was added.

Intentional adapter differences from stock: multiple independent native message rows, completion-based measured collection, `isCentered:false` conversation alignment, and `isPreview:false` to retain true edited status and spoiler interaction. Stock still uses `isCentered:true`, `isPreview:reaction == nil`. These differences already existed in baseline; this stage does not broaden them. Settings-only interaction gating and old reference-menu/history route remain byte-identical pending the root's separate context/history stage.

Messages toggles/booleans and persistence callbacks are untouched. Deleted sample inclusion, history availability, portable/plain reply switch, associated source reply data, real BlockQuote and bold ranges remain unchanged. Two-newline portable separator remains exactly the real Jerkgram transport shape; no fake quote or local newline workaround was added.

Messages sample timestamps now share one current epoch captured once per process, offset five minutes into the past. Deleted message t+60/deletion t+120; original message t+120, edited attribute/current version t+150; outgoing reply t+180. Original/current history dates are the same realistic epoch values as the message's sent/edit dates. Recreating item objects or requesting history does not move demo dates within the process. Send-style uses its own once-captured current epoch one minute in the past. The unrelated stock clock-only reaction demo retains its original 66000 timestamp and date-disabled renderer.

Native send-style text formatting and stable version values (bold, italic, code, strike, underline, spoiler) are byte-identical. Native spoiler interaction remains enabled. No real sending/formatting or archive behavior changed.

## Remaining UI risk and acceptance

Not compiled or run; no simulator/device/physical iPhone claim. Restoring full-width native params changes wrapping relative to Build187; native neighbors can change tails/merged spacing, and those intended corrections need visual comparison. The source proves hosting corrections but does **not** prove the reported quote gap is visually eliminated. Real data still contains the deliberate portable separator; do not claim a newline fix.

Record equal-theme/font/width original vs candidate frames: full group/header/explanation, inset and mask alignment, quote/content segment gap, deleted toggle row removal/restoration, portable/plain reply switch, edited indicator/history toggle, all formatted styles and spoiler reveal, large text, rotation, light/dark and translucency states. Context extraction and compact history are deliberately pending separate stages; current interim reference-menu/full-chat bridge remains present until those stages replace it.
