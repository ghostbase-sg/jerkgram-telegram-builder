# Independent history eligibility correction

This does not claim the general channel P0 is reproduced or fixed. It corrects a concrete inconsistent identity rule identified by the earlier audit.

AccountViewTracker local-only history and ChannelPolling prefer the actual stored TelegramUser.botInfo. Holes.swift and ChatHistoryPreloadManager instead used only a persistent UserDefaults bot-login marker. With a normal stored self peer and stale true marker, the native user view retains holes while the fetch/preload path suppresses every fill. That state is source-proven to prevent history filling, regardless of whether it is the user's current failure.

Use the existing `jerkgramIsBotAccount(accountPeerId:peer:)` in the existing Postbox transaction that already obtains target peers. Return its Bool alongside existing values and refuse bot-only RPC there. Remove the preload marker shortcut; the shared actual fetch boundary owns eligibility. No extra transaction/task, queue, scan, observer, store migration, marker deletion, timeout or request permission change. For missing self peer, the existing helper retains its marker fallback; real botInfo still blocks user-only history calls. Native normal-user request construction, responses, holes/index mutation and retained history are unchanged.

Cases: actual normal user + false/true marker → native fill allowed; actual bot + false/true marker → no user-only RPC; unknown self → legacy fallback. Existing helper is hash-protected; no claim that network/authenticated account runtime or actual channel-open readiness was measured. Username resolution/navigation/readiness owners remain unchanged. General P0 stays open pending actual runtime.
