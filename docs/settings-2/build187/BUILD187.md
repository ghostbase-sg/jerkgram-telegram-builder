# Settings 2.0 — Build187 Candidate / TEST

## Baseline and scope

Telegram13.2 pinned `24638bc69bd083981b178dd1e7f921eebbf7fc46`. Exact successful Build186 predecessor: remote `549187f4fbedb4a42b8e2ff27c757eae7662ca94`, run46200247268, local1635a10 (same source tree). Build187 is an appended hash-guarded stage, not a rewrite of historical materialization.

Owner clarification: leave the current About logo unchanged. The primary-logo replacement is excluded. Original Quick Reaction code must be used directly. Four named reference files were searched for but are absent locally; no claim of inspecting them.

Accepted Main, Premium/star/particles, Protected Content, Media/Stories and Interface compositions are retained. RAM remains. No feature store/schema/cleanup scope changes; no profile history deletion. Candidate/TEST only, not Stable.

## Root causes and integration evidence

All paths below are relative to materialized Telegram source, not the builder repository. The exact changed paths/hashes are `patches/settings2-build187-native-fixes.sha256.json`.

| Area | Actual native owner | Integration / minimal adaptation |
|---|---|---|
| Messages / styles | `TelegramUI/Components/Settings/QuickReactionSetupController/Sources/ReactionChatPreviewItem.swift`, `ReactionChatPreviewItem` / node | Directly instantiates original item via public factory. Retains original wallpaper/clipping/flipped bubble container, native grouped masks, layout and `TapLongTapOrDoubleTapGestureRecognizer`. Opt-in sample array, asynchronous native child preparation, grouped safe margins. Stock reaction mode retains defaults and generic animation behavior. Real native ChatMessage items render samples; native spoiler handler retained in style sample. |
| Edit history | `TelegramUI/Sources/ChatInterfaceStateContextMenus.swift`, `GhostBaseEditHistoryChatContents` | Existing history chat renderer gets transient attribute versions through AccountContext/SharedAccountContext bridge. No UserDefaults fallback or Postbox insertion for samples. ContextUI native menu dismiss completion precedes pushing history. Demo dates are actual numeric timestamps, not clock strings parsed as zero. |
| Group geometry | `ItemListUI` native `itemListNeighbors`, native input/action/checkbox rows | Balance input and preset rows now use same `.glass` renderer as switches. Decorative About identity advertises `isAlwaysPlain`; native group corner rules see a boundary. Style preview and options have different section IDs; native right-side checkbox replaces a text checkmark. No arbitrary new cornerRadius. Current logo bytes/rendering retained. |
| Message group structure | `SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift` | Native section heading “Пример сообщений” and native info/hint surround actual original Quick Reaction item. Existing real wallpaper/message content retained. Keep Chats After Removal remains under Messages. |
| Selectors / transparency | `ContactMultiselectionController`, `ContactMultiselectionControllerNode`, `EditableTokenListNode`, `PeerSelectionController` and `PresentationTheme` | Retain raw presentation, project through existing common settings surface theme, propagate one effective feed to contacts/search. Existing backdrop/material only. OFF restores raw theme. Token theme rebuild immediately replays cached native layout. See surfaces.md. |
| Ghost exceptions | `ItemListSwitchItem`, `JerkgramGhostExceptionsController` | Opt-in subtitle action with independent native switch. Blue reset in same row, gray inherited state; inherited globals participate in state refresh. Presence remains global; policy tri-state/storage unchanged. See ghost-storage.md. |
| Storage | `StorageUsageScreen` original PieChart/category and AnimatedText components | Keep actual chart. Read-only legend mode removes misleading cleanup-selection checkboxes, two-line labels/details; existing cleanup callback unchanged. Pass actual app decimal separator to native formatting. No data/schema change. See ghost-storage.md. |
| External wallet / QR / sheet | `JerkgramDonationController`, native `SheetComponent`, segmented control, `QrCode`, native buttons | Telegram itself registers ton:// and AppDelegate routes it to WalletSendScreen. Launch button now uses explicit Tonkeeper/Keeper URI aliases then external app-only universal links, never generic ton://. QR remains interoperable generic TON payload with exact issuer/recipient and no imposed amount. Native success haptic follows copy. See wallet-import.md for official references and physical gates. |
| Import picker lifecycle | `LegacyMediaPickerUI/Sources/LegacyICloudFilePicker.swift` | Opt-in defaultfalse callback-after-dismissal. Wait for UIKit Files and native Legacy wrapper completion before confirmation/error. No new delay/custom picker. Existing archive validation/merge/data methods unchanged. |

## Verification status

- Full predecessor chain reverse/hash verification: PASS, including Analytics v3 and Profile Observer source boundaries.
- Python changed scripts compile and tracked diff whitespace check: PASS.
- Native pinned MiniZip extraction safety/integrity executable: PASS on Linux.
- Actual SQLCipher schema/identity/transaction rollback/encrypted-header executable: PASS on Linux (`--sql-only`).
- Common material/visibility regression checks: 9 PASS, 1 SKIP (Swift unavailable).
- Donation/import source checks: 11 PASS; not evidence of Tonkeeper opening or modal animations.
- Added native Foundation fixture assertions for all four external wallet routes, exact recipient/jetton and no amount/internal scheme. Existing native fixtures cover numeric full precision, decimal grouping, Ghost policy, archive merge/rollback. These run on macOS before full Bazel; local Swift is unavailable.
- Full iOS/Bazel compilation: pending GitHub Actions. No local Xcode/device available.
- General channel loading P0 remains OPEN: static audit does not establish a common resolver/navigation defect; six common route owners match pinned source. About entry points use normal links and do not wait on the obsolete history helper. No speculative global channel patch. See ../channel-audit.md. Source/CI cannot certify all user-account channel routes.

## Physical acceptance gates (not claimed passed)

1. Tonkeeper: GRAM/USDT open externally immediately; exact receiver/token, empty amount; close/return/repeated taps never reveal Telegram WalletSendScreen. No-wallet fallback works. Decode rendered QR and owner originals; scan with actual wallet.
2. Import: select/cancel/interactive dismissal/reopen/fast invalid archive/valid test archive, confirmation after Files and wrapper close; verify actual restored data and existing data preservation. Native data fixtures complement but do not replace this UI test.
3. Messages: bubbles actually appear; edited marker; hold edited message opens native context menu; history opens real renderer; settings update deleted/history/portable samples. Style seven modes including native spoiler tap. Insets/corners/hint in both themes and larger text.
4. Selectors: contacts/chats/search/results/empty/nav share material ON; exact native restoration OFF; selected chips and search survive theme change. Accepted screens remain composed as approved.
5. Ghost: inherit/ON/OFF, blue inline reset without toggling switch, global changes, reopen/relaunch, account isolation; presence unchanged.
6. Storage: readable chart/category/title/percent/size, decimal locale, accurate read-only cleanup legend; no history deletion. Balances preserve full precision and Stars/GRAM independence.
7. General channel loading: actual user and bot routes from Settings/search/message/profile/t.me; pending runtime root cause must not be described as fixed.
