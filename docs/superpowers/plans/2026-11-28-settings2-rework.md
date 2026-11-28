# Settings 2.0 accepted-design rework implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development. Execute the existing accepted design; no design approval loop.

**Goal:** Replace rejected Build185 screen composition with actual Telegram13.2 screen/component composition while retaining Jerkgram settings, data and account semantics.
**Architecture:** Keep shipped Build185 (remote ff6f4e6fe5d9fdb55b48016d299744fac818763c) frozen. Make an ordered guarded source successor on the materialized candidate. Reuse current Telegram controllers/components, expose minimal data/callback adapters when private; use existing stores only. No runtime hooks/global layout patches.
**Tech Stack:** Telegram13.2 pinned24638bc69bd083981b178dd1e7f921eebbf7fc46, UIKit/AsyncDisplayKit/ComponentFlow/Swift/Bazel, SQLCipher.
**Spec:** docs/settings-2/rework/build185-rejected.ru.md; docs/settings-2/approved-requirements.ru.md; approved HTML and original screenshots.

## Global constraints

- Build185 is rejected. Next IPA is a test candidate; never label Stable before actual acceptance.
- No redesign/permission loop; no loss of feature storage, inheritance, history or account isolation.
- No invented icons, token addresses or QR payloads. Native components require precise source/owner evidence.
- No whole-history scans in hot UI paths; no new always-on processing.
- Native macOS compilation and device visual/runtime results are different evidence.

## Review focus

- Long RU values, Dynamic Type, narrow widths: Telegram rows must reserve controls and wrap labels correctly.
- Theme/transparency/scroll: native headers must not overlap navigation; no solid rectangles against glass.
- Ghost inheritance: inherited/on/off cannot collapse to two stored states.
- Unique local archives: storage cleanup cannot delete Telegram cache or unrecoverable user history by default.
- Wallet links: exact verified currency identity and selected destination; no automatic payment.

## Tasks

- [ ] Inventory all current Jerkgram routes, original owners, reference images and acceptance status; record screen-level evidence in docs/settings-2/rework/.
- [ ] Storage: read full StorageUsageScreen and dependent chart/clear UI; integrate native chart center, segments/legend/selection/progress with real local measurements; investigate profile DB size and retention without deleting existing data.
- [ ] Premium/balances: read full original Premium intro and Stars/Wallet presentation; reuse screen header/scroll/background machinery; native symbols/formatting and correct feature grouping, account overrides unchanged.
- [ ] About/donation: native scroll header and existing raw plane asset; native sheet/segments/QR/buttons; decode supplied references, verify TON/jetton links from official sources, retain exact wallet address.
- [ ] General rows/Ghost: correct owner-level native list construction/widths; replace exception action-sheet rows with native switches retaining explicit reset-to-inherit and profile-vs-expansion actions.
- [ ] Messages/media: use complete Telegram preview container/wallpaper/context rendering; native attributed format previews/spoilers; native MessageAutoRemove container dimensions and scrolling. Retain blocked-content/message settings and local semantics.
- [ ] Channels: trace all affected resolver/presentation owners; implement only established root cause; device transition acceptance must remain pending without an iPhone run.
- [ ] Integrate one guarded successor with exact source restoration, compile/review all cross-module imports/APIs/ownership, and one combined test IPA. Track unverified visual cases explicitly.
