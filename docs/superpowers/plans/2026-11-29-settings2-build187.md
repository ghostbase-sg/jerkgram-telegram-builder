# Settings2 Build187 implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:executing-plans or superpowers:subagent-driven-development. Execute the already accepted design; no redesign approval loop.

**Goal:** Repair the remaining Settings2 defects on visually reviewed Candidate186 without revisiting accepted screen designs.
**Architecture:** One guarded successor of the exact compiled Build186 tree. Preserve existing preference/account/history semantics. Reuse native Telegram owners for list neighbors, previews, contact lists, modal file picker and wallet launching.
**Tech Stack:** Telegram13.2 pin24638bc69bd083981b178dd1e7f921eebbf7fc46, UIKit/AsyncDisplayKit/ComponentFlow, Swift/Bazel, existing SQLCipher/archive.
**Spec:** docs/settings-2/build187/requirements.ru.md; earlier original reference images/native source and docs/settings-2/rework/BUILD186.md.

## Global constraints

- Preserve accepted Main/Premium/Protected/Media/Interface designs and RAM display. Only shared systemic corrections there.
- No new feature, data deletion, storage schema migration, payment amount or automatic transaction.
- Presence remains account-global. Inherit/explicit ON/explicit OFF remain separate.
- Build187 Candidate/TEST, no Stable until owner acceptance.
- Physical iPhone behavior and source/CI evidence must be reported separately.

## Review focus

- URL open must bypass Telegram's own ton scheme and not queue an internal transfer behind the sheet.
- Picker/confirmation/progress presentation must not compete with dismissing modals.
- Preview/header neighbors must create real group boundaries, never arbitrary corner radii.
- Inline inherited reset must remain independent of the full-row toggle and native switch.
- Changing inherited global state must preserve custom peer overrides and account isolation.

## Tasks

- [ ] Reconstruct exact successful Build186 source and locate four named original reference images.
- [ ] Trace external wallet opening and modal import root causes; minimally reuse native APIs, verified Tonkeeper links and HapticFeedback; document missing physical checks.
- [ ] Reuse QuickReaction/ForwardPrivacy preview container and native context extraction/history interface; restore actual long-press and native formatting preview.
- [ ] Repair native group neighbor descriptors and common surface/theme propagation, including contact lists/search/empty state; retain OFF native behavior.
- [ ] Compact native Ghost switch subtitle reset; preserve tri-state semantics and refresh. Clarify captions without changing algorithms.
- [ ] Storage spacing/localized units; remove misleading deletion selection while keeping actual cleanup scope and profile-data preservation.
- [ ] Identify primary existing logo; ask only if evidence cannot distinguish legitimate variants. Fix native list composition/scroll.
- [ ] Guarded source integration, targeted native verification, real combined macOS IPA build and first-minutes observation. Keep runtime acceptance open where unavailable.
