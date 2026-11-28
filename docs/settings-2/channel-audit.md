# Channel-opening audit: static evidence and unresolved P0

Date: 2026-11-27. Read-only source: `../analytics-v3-source-13.2`. Source Git HEAD is exactly `24638bc69bd083981b178dd1e7f921eebbf7fc46`; its working tree contains the materialized Jerkgram changes. Comparisons below use `git show HEAD:<path>` against the current file, not another checkout assumed to be equivalent. This audit writes only this report.

**Result: no statically proven cause of a general channel-opening stall was found.** The Settings About patch removes its history subscription and uses native URL navigation, but cannot be called a fix for channels opened from the chat list, search, messages or profiles. There is no device, account credential, Mac/Xcode runtime or runtime trace here. The user-reported general loading failure remains an unresolved P0.

## Route map and comparison with pinned HEAD

Line references below name the materialized source, relative to its root. A byte comparison against `git show HEAD:<path>` confirmed that all six common resolver/navigation files listed as identical really are identical, not merely missing obvious Jerkgram markers.

| Entry route | Actual owners and dependencies | Comparison / conclusion |
| --- | --- | --- |
| Existing chat-list channel | `ChatListUI/Sources/ChatListController.swift:1454` `mainContainerNode.peerSelected`; native `navigateToChatController` calls around 1526/1562 | ChatListController is modified for filter ordering, performance recording and visible routes. No replacement of the native channel navigation callback was found in its diff. |
| Search peer result | Same controller, search result callback ending at `:1866` | Passes the actual `EnginePeer` into the common navigator; forum threads use `navigateToForumThread`. Does not pass through Settings About. |
| Search message result | Same controller `:1822` | Uses the common navigator with `.message(id:...)`; resolved peer is carried into navigation. |
| Message author/peer/channel link | `TelegramUI/Sources/Chat/ChatControllerOpenPeer.swift:137`, navigation at `:237` | **Identical to HEAD.** Ordinary peer links converge on the same navigator; no About history gate. |
| Profile “Message”/open channel | `TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenPerformButtonAction.swift:24–50` | `.message` routes through `navigateToChatController`; linked discussion uses its own peer. No Settings About dependency. |
| Public `t.me/<username>` | `TelegramUI/Sources/OpenUrl.swift` → `SharedAccountContext.swift:2433–2449` → `UrlHandling/Sources/UrlHandling.swift:980–1025` → `resolvePeerByName` → `OpenResolvedUrl.swift:138` → native open-peer callback | `UrlHandling.swift`, `OpenResolvedUrl.swift` and the resolver file are **identical to HEAD**. OpenUrl's only diff is `tg://openmessage?user_id=N` normalization at `:504`; it does not intercept public channel URLs. |
| Private/direct channel ID or `t.me/c/...` | `UrlHandling.swift:999–1012`, `:1249`; cached peer lookup, then `engine.peers.findChannelById` when necessary | `FindChannelById.swift` is **identical to HEAD**. It requests `channels.getChannels` and maps errors to nil. An uncached inaccessible private channel is not guaranteed to resolve; this is not proof of a regression or infinite wait. |
| Channel message URL / discussion | `UrlHandling.swift:1107–1166`, `:1249–1324`; `OpenResolvedUrl.swift:382–410` | Message IDs and optional reply-thread results pass to native message/thread navigation. These URL files are **identical to HEAD**. Thread fetch is a distinct route and should be distinguished from opening a channel's main timeline in any reproduction. |
| Join/invite URL | `OpenResolvedUrl.swift:453` `.join(link)` | Native invite preview/join branch; distinct from public username lookup. No Settings About dependency. |
| Common navigation | `TelegramUI/Sources/NavigateToChatController.swift:24–81`, `:280–334` | **Identical to HEAD.** Ensures local peer availability, evaluates age-verification/forum state, then creates/reuses `ChatControllerImpl` and pushes via native navigation. |

The profile button owner was inspected at its route call sites; this report does not claim its entire large source file is identical to HEAD.

## Username and peer loading

`TelegramCore/Sources/TelegramEngine/Peers/ResolvePeerByName.swift:20–71` is identical to HEAD. It reads the resolution cache, otherwise emits `.progress`, requests `contacts.resolveUsername`, stores parsed peers and cache, then emits `.result(peerId)`. Its caught RPC error becomes `.result(nil)`. There is no new Jerkgram history, observer or GhostMode dependency in this function.

`TelegramEngine/Peers/TelegramEnginePeers.swift:603–618` maps that result to an `EnginePeer` using a Postbox transaction. Although that large file has Jerkgram additions elsewhere, this resolver wrapper still follows the native implementation.

`FindChannelById.swift:6–35` is also identical: `channels.getChannels` → caught result/nil → transaction updates peers → peer/nil. Neither route statically proves that a live request always terminates: transport, flood waits, service state and account access still require runtime evidence. No new unconditional `.never()` was found in these resolver paths.

## Settings About patch: what it proves and what it does not

Current owner: `SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift`.

1. `:1837–1843` `jerkgramVisibleFeed` emits an initial value and subscribes to source only while visible. `:20–36` the specialized controller reports visibility from `viewDidAppear` / `viewWillDisappear`; `:4099` wires it to the promise.
2. `:1846–1900` `jerkgramAboutChannelState` resolves the username before constructing the history view. `.progress` maps to `.loading`; `.result(nil)` maps to `.unavailable`.
3. After a peer resolves, `:1866–1882` subscribes to a direct Postbox history view. `:1883–1887` defines polling as **`.single(Void()) |> then(polledChannel(...))`**. Therefore `combineLatest(history, poll)` does **not** require a successful network poll before emitting.
4. `Postbox/Sources/Postbox.swift:3902–3930` creates the mutable history view and unconditionally emits its initial snapshot with `subscriber.putNext(...)`. About's mapping at `:1889–1899` does **not** check `view.isLoading`, hole flags or whether messages exist. An empty/loading snapshot already produces `.available(peer, preview: "")`.
5. The row at `:1333–1359` becomes selectable when a peer is present and calls `openAboutChannel`; its direct native navigation closure is at `:4114–4132`.

**Consequently, cold/empty history or a polling RPC that has not completed is not, by itself, a statically sufficient explanation for the persistent About “loading” state.** It would still take an unresolved username request, an unavailable/not-running Postbox queue, visibility/lifecycle issue, or another runtime condition to prevent the first available state. None has been reproduced here.

Prepared builder patch: `patches/settings2-channel-links.patch`. It replaces About's two state-dependent channel rows with URL actions, returns an immediate unused feed value, and opens only the two approved links with `sharedContext.openExternalUrl(... forceExternal: false ...)`. That is a concrete removal of optional history/polling work and makes taps independent of preview hydration. It delegates username progress, errors and navigation to native URL handling. It does not change the common resolver, common navigator or common chat readiness logic.

Recommended wording: “About project links now use native URL navigation and no longer subscribe to preview history.” Do not claim “fixed general channel loading” or “proved cold history caused infinite loading.” If the same username request stalls in the native resolver, this patch does not repair that request.

## Common history/readiness seams changed by Jerkgram

### Actual bot account versus persistent bot marker

`TelegramCore/Sources/State/AccountViewTracker.swift:2196–2207` adds `jerkgramBotHistoryView`. It checks the **stored account self peer's** `TelegramUser.botInfo`. For normal user accounts it returns the passed native history signal; for bot accounts it constructs a local-only view with `trackHoles: false`, `locallyAvailableOnly: true`. Around-interest, around-ID and around-index entry points now use this wrapper (`:2290`, `:2299`, `:2317`). The added self-peer transaction is common work, but no cyclic dependency or unconditional user-account suppression is demonstrated.

`Postbox/Sources/MessageHistoryView.swift:306–322`, `:418`, `:441`, `:574`, `:764` adds local-only loaded state with no holes. Crucially, the default is false and the helper returns the original `HistoryViewState` when false. The ordinary user's native view is not unconditionally forced into this mode.

There is an **inconsistency worth testing**, not a proven general failure: `State/Sync/JerkgramStateHooks.swift:4–8` `ghostBaseIsBotAccount` reads `UserDefaults` key `jerkgram.BotAccount.<accountPeerId>`, while the history-view wrapper uses the actual stored self peer. `State/Holes.swift:429` skips fetching and emits nil when the marker says bot; `State/ChatHistoryPreloadManager.swift:99–102` skips preload for the same marker. `State/Sync/ChannelPolling.swift:126` uses `jerkgramIsBotAccount`, which prefers actual peer data.

A stale true marker on a real user could therefore suppress user history-hole fetching while the UI still expects normal server history. That conditional dataflow is demonstrable; **the required stale-marker state is not demonstrated**. The inspected marker writer is actual bot authorization (`Authorization.swift:1578–1582`), and a normal Telegram user cannot ordinarily share a bot's identity. Do not present this as the user's root cause. If runtime evidence confirms the mismatch, the smallest correction would make hole/preload bot decisions prefer the stored self peer with marker fallback, matching `jerkgramIsBotAccount`; do not broadly delete bot guards or clear retained history.

### Chat readiness

`TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift:664–676` requires `contentDataReady`, `wallpaperReady` and `presentationReady`, filters for true and takes one. These readiness lines are unchanged in that file's materialized diff. Its current additions concern a retired no-op source diagnostic, forwarding/translation, saved-tag filter generations, and unread count filtering; no new observer/storage-status wait was added to this readiness conjunction.

`ChatHistoryViewForLocation.swift:117–147` adds a bot check for **CloudUser business intro only**, bypassing that optional intro for bots. Channels use the existing `.single(true)` branch. It cannot by this branch alone explain loading for every channel.

`ChatHistoryViewForLocation.swift:164` retains the native initial-history wait when `view.isLoading` or an empty view still has holes. Thus history-hole suppression is a plausible diagnostic seam for a timeline stuck in loading, but it does not establish that a tap never reaches the chat controller. Route progress and timeline loading must be observed separately.

### GhostMode, profile observer and bot diagnostics

- `State/SynchronizePeerReadState.swift:254–259` GhostMode ReadMessages suppresses the **outbound read-state push** by returning `.single(readState)`. It does not replace username resolution or channel-history fetch with `.never()`. Presence, consumed-content and story-view guards live in their corresponding operations. No static path from those guards to a mandatory channel-open result was identified.
- `JerkgramProfileObserver.swift:146–157` `submit` rejects non-CloudUser peers and enqueues admitted work to a utility queue. Its native peer merge/full-user hooks (`:365–391`; `TelegramEngine/Peers/UpdateCachedPeerData.swift:295`) do not await observer storage readiness before returning a channel peer. A channel is a different peer namespace. Registry/admission locking can add synchronous work, but no observed deadlock or route-wide wait is established by this inspection.
- `Network/Network.swift:1378–1480` wraps normal requests with optional bot bridge observations. Request success/error still forwards to the original subscriber and `requestService.add(request)` is still called. `State/JerkgramBotBridgeDiagnostics.swift:228–246` takes a registration lock, releases it, then calls scope methods. Scope begin/observe (`:158–204`) has bounded flight bookkeeping. No new request suppression for `contacts.resolveUsername` / `channels.getChannels` was found. This is not a measurement of lock latency or proof that no runtime lock issue exists.

## Recommended next evidence; no speculative global patch

The supplied evidence does not justify changing the common channel resolver or removing readiness gates. Keep the narrow About patch scoped to its stated behavior. Do not remove GhostMode/bot/observer protections as a purported P0 fix.

The smallest useful runtime trace should capture the failing route, whether the current account is user or bot, whether the peer resolved, whether `navigateToChatControllerImpl` created a controller, and which readiness input remains false. For a timeline failure capture history `isLoading`, hole flags and whether hole fetching was skipped. Compare actual self `botInfo` with the persistent bot marker without exposing tokens or message bodies. Record RPC completion/error class for the resolver and channel request. Exercise one already cached subscribed channel, one uncached public username, one accessible private channel, a channel-message link, and the exact failing entry point. This discriminates a resolver spinner from navigation readiness or empty-history loading.

No functional common-route patch is recommended without that evidence. No build, reproduction, request against an account, performance measurement, push, commit or source mutation was performed by this audit.
