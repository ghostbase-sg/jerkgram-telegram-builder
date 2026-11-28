# Build 183 — индекс изменений относительно Official Telegram 13.2

Индекс построен из Git delta исходного импорта. Группировка следует Bazel-модулям и путям. Фактические владельцы поведения и контракты подлежат проверке на следующем этапе.

A — добавлен, M — изменён, D — удалён. Сборочная обвязка Phase 1A находится в отдельном коммите.

| Владелец | A | M | D |
|---|---:|---:|---:|
| .github | 0 | 0 | 1 |
| AccountContext | 2 | 3 | 0 |
| AsyncDisplayKit | 0 | 1 | 0 |
| AuthorizationUI | 0 | 5 | 0 |
| AvatarNode | 0 | 1 | 0 |
| BuildConfig | 0 | 2 | 0 |
| Bundles / BUILD | 0 | 1 | 0 |
| Bundles / BroadcastUpload | 0 | 1 | 0 |
| Bundles / NotificationContent | 0 | 1 | 0 |
| Bundles / NotificationService | 0 | 1 | 0 |
| Bundles / Share | 0 | 1 | 0 |
| Bundles / SiriIntents | 0 | 1 | 0 |
| Bundles / Telegram-iOS | 72 | 2 | 0 |
| Bundles / WidgetKitWidget | 0 | 1 | 0 |
| ChatListUI | 0 | 6 | 0 |
| ChatPresentationInterfaceState | 0 | 2 | 0 |
| Components | 0 | 1 | 0 |
| Dependencies / td | 0 | 1 | 0 |
| Dependencies / webrtc | 0 | 5 | 0 |
| Display | 1 | 2 | 0 |
| GalleryUI | 0 | 5 | 0 |
| ItemListPeerItem | 0 | 1 | 0 |
| ItemListUI | 0 | 5 | 0 |
| JerkgramCore | 9 | 0 | 0 |
| ListMessageItem | 0 | 1 | 0 |
| MediaPlayer | 0 | 2 | 0 |
| Postbox | 1 | 3 | 0 |
| RMIntro | 0 | 1 | 0 |
| SettingsUI | 7 | 12 | 0 |
| ShareController | 0 | 1 | 0 |
| TelegramApi | 0 | 1 | 0 |
| TelegramCallsUI | 0 | 1 | 0 |
| TelegramCore | 16 | 63 | 0 |
| TelegramPresentationData | 2 | 2 | 0 |
| TelegramUI | 8 | 25 | 0 |
| TelegramUI / Calls | 0 | 1 | 0 |
| TelegramUI / Chat | 1 | 25 | 0 |
| TelegramUI / ChatTitleView | 0 | 1 | 0 |
| TelegramUI / EmojiStatusSelectionComponent | 0 | 1 | 0 |
| TelegramUI / Gifts | 0 | 6 | 0 |
| TelegramUI / PeerInfo | 2 | 27 | 0 |
| TelegramUI / Settings | 0 | 3 | 0 |
| TelegramUI / Stars | 0 | 3 | 0 |
| TelegramUI / StorageUsageScreen | 0 | 1 | 0 |
| TelegramUI / Stories | 0 | 3 | 0 |
| TelegramUI / TextProcessingScreen | 0 | 2 | 0 |
| TelegramUI / TranslateHeaderPanelComponent | 0 | 1 | 0 |
| TelegramUI / VideoMessageCameraScreen | 0 | 1 | 0 |
| TelegramUI / Wallet | 0 | 1 | 0 |
| TelegramUniversalVideoContent | 0 | 2 | 0 |
| TranslateUI | 0 | 2 | 0 |
| WidgetItems | 0 | 1 | 0 |
| openssl | 0 | 1 | 0 |

## Пути по владельцам

<details><summary>.github · 1</summary>

- D `.github/workflows/build.yml`

</details>

<details><summary>AccountContext · 5</summary>

- M `submodules/AccountContext/Sources/AccountContext.swift`
- M `submodules/AccountContext/Sources/ChatController.swift`
- A `submodules/AccountContext/Sources/JerkgramLocalGramBalance.swift`
- A `submodules/AccountContext/Sources/JerkgramLocalGramBalanceSignal.swift`
- M `submodules/AccountContext/Sources/UniversalVideoNode.swift`

</details>

<details><summary>AsyncDisplayKit · 1</summary>

- M `submodules/AsyncDisplayKit/BUILD`

</details>

<details><summary>AuthorizationUI · 5</summary>

- M `submodules/AuthorizationUI/Sources/AuthorizationSequencePasswordEntryController.swift`
- M `submodules/AuthorizationUI/Sources/AuthorizationSequencePasswordEntryControllerNode.swift`
- M `submodules/AuthorizationUI/Sources/AuthorizationSequencePhoneEntryController.swift`
- M `submodules/AuthorizationUI/Sources/AuthorizationSequencePhoneEntryControllerNode.swift`
- M `submodules/AuthorizationUI/Sources/AuthorizationSequenceSplashController.swift`

</details>

<details><summary>AvatarNode · 1</summary>

- M `submodules/AvatarNode/Sources/PeerAvatar.swift`

</details>

<details><summary>BuildConfig · 2</summary>

- M `submodules/BuildConfig/PublicHeaders/BuildConfig/BuildConfig.h`
- M `submodules/BuildConfig/Sources/BuildConfig.m`

</details>

<details><summary>Bundles / BUILD · 1</summary>

- M `Telegram/BUILD`

</details>

<details><summary>Bundles / BroadcastUpload · 1</summary>

- M `Telegram/BroadcastUpload/BroadcastUploadExtension.swift`

</details>

<details><summary>Bundles / NotificationContent · 1</summary>

- M `Telegram/NotificationContent/NotificationViewController.swift`

</details>

<details><summary>Bundles / NotificationService · 1</summary>

- M `Telegram/NotificationService/Sources/NotificationService.swift`

</details>

<details><summary>Bundles / Share · 1</summary>

- M `Telegram/Share/ShareRootController.swift`

</details>

<details><summary>Bundles / SiriIntents · 1</summary>

- M `Telegram/SiriIntents/IntentHandler.swift`

</details>

<details><summary>Bundles / Telegram-iOS · 74</summary>

- M `Telegram/Telegram-iOS/Info.plist`
- M `Telegram/Telegram-iOS/InfoBazel.plist`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkReveal@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkReveal@3x.png`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkRevealIpad.png`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkRevealIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkRevealLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkRevealNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkRevealNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkReveal.alticon/JerkGramInkRevealNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolid@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolid@3x.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolidIpad.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolidIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolidLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolidNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolidNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramInkSolid.alticon/JerkGramInkSolidNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveReveal@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveReveal@3x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveRevealIpad.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveRevealIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveRevealLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveRevealNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveRevealNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveReveal.alticon/JerkGramOliveRevealNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolid@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolid@3x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolidIpad.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolidIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolidLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolidNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolidNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramOliveSolid.alticon/JerkGramOliveSolidNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustReveal@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustReveal@3x.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustRevealIpad.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustRevealIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustRevealLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustRevealNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustRevealNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustReveal.alticon/JerkGramRustRevealNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolid@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolid@3x.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolidIpad.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolidIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolidLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolidNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolidNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramRustSolid.alticon/JerkGramRustSolidNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelReveal@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelReveal@3x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelRevealIpad.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelRevealIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelRevealLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelRevealNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelRevealNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelReveal.alticon/JerkGramSteelRevealNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolid@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolid@3x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolidIpad.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolidIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolidLargeIpad@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolidNotificationIcon.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolidNotificationIcon@2x.png`
- A `Telegram/Telegram-iOS/JerkGramSteelSolid.alticon/JerkGramSteelSolidNotificationIcon@3x.png`
- A `Telegram/Telegram-iOS/JerkgramGlassReveal.icon/Assets/Oval.svg`
- A `Telegram/Telegram-iOS/JerkgramGlassReveal.icon/Assets/Plane.svg`
- A `Telegram/Telegram-iOS/JerkgramGlassReveal.icon/icon.json`
- A `Telegram/Telegram-iOS/JerkgramGlassSolid.icon/Assets/Oval.svg`
- A `Telegram/Telegram-iOS/JerkgramGlassSolid.icon/Assets/Plane.svg`
- A `Telegram/Telegram-iOS/JerkgramGlassSolid.icon/icon.json`
- A `Telegram/Telegram-iOS/JerkgramGlassUIPreviews/JerkgramGlassRevealPreview.png`
- A `Telegram/Telegram-iOS/JerkgramGlassUIPreviews/JerkgramGlassSolidPreview.png`

</details>

<details><summary>Bundles / WidgetKitWidget · 1</summary>

- M `Telegram/WidgetKitWidget/TodayViewController.swift`

</details>

<details><summary>ChatListUI · 6</summary>

- M `submodules/ChatListUI/Sources/ChatListController.swift`
- M `submodules/ChatListUI/Sources/ChatListFilterPresetListController.swift`
- M `submodules/ChatListUI/Sources/Node/ChatListItemStrings.swift`
- M `submodules/ChatListUI/Sources/Node/ChatListNodeEntries.swift`
- M `submodules/ChatListUI/Sources/Node/ChatListNodeLocation.swift`
- M `submodules/ChatListUI/Sources/TabBarChatListFilterController.swift`

</details>

<details><summary>ChatPresentationInterfaceState · 2</summary>

- M `submodules/ChatPresentationInterfaceState/Sources/ChatPresentationInterfaceState.swift`
- M `submodules/ChatPresentationInterfaceState/Sources/ChatTextFormat.swift`

</details>

<details><summary>Components · 1</summary>

- M `submodules/Components/ViewControllerComponent/Sources/ViewControllerComponent.swift`

</details>

<details><summary>Dependencies / td · 1</summary>

- M `third-party/td/BUILD`

</details>

<details><summary>Dependencies / webrtc · 5</summary>

- M `third-party/webrtc/BUILD`
- M `third-party/webrtc/absl/BUILD`
- M `third-party/webrtc/crc32c/BUILD`
- M `third-party/webrtc/pffft/BUILD`
- M `third-party/webrtc/rnnoise/BUILD`

</details>

<details><summary>Display · 3</summary>

- A `submodules/Display/Source/GhostBaseGlass.swift`
- M `submodules/Display/Source/Navigation/NavigationController.swift`
- M `submodules/Display/Source/ViewController.swift`

</details>

<details><summary>GalleryUI · 5</summary>

- M `submodules/GalleryUI/Sources/ChatItemGalleryFooterContentNode.swift`
- M `submodules/GalleryUI/Sources/GalleryController.swift`
- M `submodules/GalleryUI/Sources/Items/ChatImageGalleryItem.swift`
- M `submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift`
- M `submodules/GalleryUI/Sources/SecretMediaPreviewController.swift`

</details>

<details><summary>ItemListPeerItem · 1</summary>

- M `submodules/ItemListPeerItem/Sources/ItemListPeerItem.swift`

</details>

<details><summary>ItemListUI · 5</summary>

- M `submodules/ItemListUI/Sources/ItemListController.swift`
- M `submodules/ItemListUI/Sources/ItemListControllerNode.swift`
- M `submodules/ItemListUI/Sources/Items/ItemListInfoItem.swift`
- M `submodules/ItemListUI/Sources/Items/ItemListMultilineInputItem.swift`
- M `submodules/ItemListUI/Sources/Items/ItemListSwitchItem.swift`

</details>

<details><summary>JerkgramCore · 9</summary>

- A `submodules/JerkgramCore/BUILD`
- A `submodules/JerkgramCore/Sources/JerkgramArchiveTransaction.swift`
- A `submodules/JerkgramCore/Sources/JerkgramArchiveV2.swift`
- A `submodules/JerkgramCore/Sources/JerkgramIndex.swift`
- A `submodules/JerkgramCore/Sources/JerkgramModels.swift`
- A `submodules/JerkgramCore/Sources/JerkgramRetention.swift`
- A `submodules/JerkgramCore/Sources/JerkgramStore.swift`
- A `submodules/JerkgramCore/Sources/JerkgramTextDiff.swift`
- A `submodules/JerkgramCore/Sources/JerkgramTimeMachineIndex.swift`

</details>

<details><summary>ListMessageItem · 1</summary>

- M `submodules/ListMessageItem/Sources/ListMessageSnippetItemNode.swift`

</details>

<details><summary>MediaPlayer · 2</summary>

- M `submodules/MediaPlayer/Sources/ChunkMediaPlayerV2.swift`
- M `submodules/MediaPlayer/Sources/MediaPlayerNode.swift`

</details>

<details><summary>Postbox · 4</summary>

- A `submodules/Postbox/Sources/LocalSavedTagsTable.swift`
- M `submodules/Postbox/Sources/MessageHistoryTable.swift`
- M `submodules/Postbox/Sources/MessageHistoryView.swift`
- M `submodules/Postbox/Sources/Postbox.swift`

</details>

<details><summary>RMIntro · 1</summary>

- M `submodules/RMIntro/Sources/platform/ios/RMIntroViewController.m`

</details>

<details><summary>SettingsUI · 19</summary>

- M `submodules/SettingsUI/BUILD`
- M `submodules/SettingsUI/Sources/DeleteAccountOptionsController.swift`
- A `submodules/SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift`
- A `submodules/SettingsUI/Sources/Jerkgram/JerkgramArchive.swift`
- A `submodules/SettingsUI/Sources/Jerkgram/JerkgramArchiveFlowController.swift`
- A `submodules/SettingsUI/Sources/Jerkgram/JerkgramDataAndBackupController.swift`
- A `submodules/SettingsUI/Sources/Jerkgram/JerkgramGramEditorController.swift`
- A `submodules/SettingsUI/Sources/Jerkgram/JerkgramSettingsStore.swift`
- A `submodules/SettingsUI/Sources/Jerkgram/JerkgramStarsEditorController.swift`
- M `submodules/SettingsUI/Sources/Language Selection/LocalizationListController.swift`
- M `submodules/SettingsUI/Sources/Language Selection/LocalizationListControllerNode.swift`
- M `submodules/SettingsUI/Sources/Notifications/Exceptions/NotificationExceptions.swift`
- M `submodules/SettingsUI/Sources/Privacy and Security/PrivacyIntroController.swift`
- M `submodules/SettingsUI/Sources/Privacy and Security/Recent Sessions/RecentSessionsController.swift`
- M `submodules/SettingsUI/Sources/Privacy and Security/RecentSessionScreen.swift`
- M `submodules/SettingsUI/Sources/Search/SettingsSearchableItems.swift`
- M `submodules/SettingsUI/Sources/Themes/ThemeSettingsAppIconItem.swift`
- M `submodules/SettingsUI/Sources/Themes/ThemeSettingsChatPreviewItem.swift`
- M `submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift`

</details>

<details><summary>ShareController · 1</summary>

- M `submodules/ShareController/Sources/ShareController.swift`

</details>

<details><summary>TelegramApi · 1</summary>

- M `submodules/TelegramApi/Sources/TLObjectSupport.swift`

</details>

<details><summary>TelegramCallsUI · 1</summary>

- M `submodules/TelegramCallsUI/Sources/CallControllerNodeV2.swift`

</details>

<details><summary>TelegramCore · 79</summary>

- M `submodules/TelegramCore/BUILD`
- M `submodules/TelegramCore/Sources/Account/Account.swift`
- M `submodules/TelegramCore/Sources/Account/AccountManager.swift`
- M `submodules/TelegramCore/Sources/ApiUtils/ReactionsMessageAttribute.swift`
- M `submodules/TelegramCore/Sources/ApiUtils/StoreMessage_Telegram.swift`
- M `submodules/TelegramCore/Sources/Authorization.swift`
- M `submodules/TelegramCore/Sources/Network/FetchV2.swift`
- A `submodules/TelegramCore/Sources/Network/JerkgramDownloadBoostPolicy.swift`
- M `submodules/TelegramCore/Sources/Network/Network.swift`
- M `submodules/TelegramCore/Sources/PendingMessages/EnqueueMessage.swift`
- A `submodules/TelegramCore/Sources/PendingMessages/JerkgramDeletedReplyText.swift`
- M `submodules/TelegramCore/Sources/PendingMessages/StandaloneSendMessage.swift`
- A `submodules/TelegramCore/Sources/Settings/JerkgramLocalAppearanceSettings.swift`
- A `submodules/TelegramCore/Sources/Settings/JerkgramLocalAppearanceStore.swift`
- M `submodules/TelegramCore/Sources/State/AccountStateEventHub.swift`
- M `submodules/TelegramCore/Sources/State/AccountStateManager.swift`
- M `submodules/TelegramCore/Sources/State/AccountViewTracker.swift`
- M `submodules/TelegramCore/Sources/State/ChatHistoryPreloadManager.swift`
- M `submodules/TelegramCore/Sources/State/FetchChatList.swift`
- M `submodules/TelegramCore/Sources/State/HistoryViewStateValidation.swift`
- M `submodules/TelegramCore/Sources/State/Holes.swift`
- A `submodules/TelegramCore/Sources/State/JerkgramBotBridgeDiagnostics.swift`
- A `submodules/TelegramCore/Sources/State/JerkgramBotBridgeHistory.swift`
- A `submodules/TelegramCore/Sources/State/JerkgramBotReplayPolicy.swift`
- A `submodules/TelegramCore/Sources/State/JerkgramRetainedChat.swift`
- M `submodules/TelegramCore/Sources/State/ManagedAccountPresence.swift`
- M `submodules/TelegramCore/Sources/State/ManagedAutoremoveMessageOperations.swift`
- M `submodules/TelegramCore/Sources/State/ManagedLocalInputActivities.swift`
- M `submodules/TelegramCore/Sources/State/ManagedSynchronizeConsumeMessageContentsOperations.swift`
- M `submodules/TelegramCore/Sources/State/ManagedSynchronizePinnedChatsOperations.swift`
- M `submodules/TelegramCore/Sources/State/ManagedSynchronizeViewStoriesOperations.swift`
- M `submodules/TelegramCore/Sources/State/MessageReactions.swift`
- M `submodules/TelegramCore/Sources/State/NonMemberChannelReadState.swift`
- M `submodules/TelegramCore/Sources/State/PendingMessageManager.swift`
- M `submodules/TelegramCore/Sources/State/Sync/ChannelPolling.swift`
- A `submodules/TelegramCore/Sources/State/Sync/JerkgramStateHooks.swift`
- M `submodules/TelegramCore/Sources/State/Sync/StateReplay+Messages.swift`
- M `submodules/TelegramCore/Sources/State/Sync/StateReplay+Peers.swift`
- M `submodules/TelegramCore/Sources/State/Sync/SyncResolve.swift`
- M `submodules/TelegramCore/Sources/State/Sync/UpdateInterpreter+Peers.swift`
- M `submodules/TelegramCore/Sources/State/SynchronizePeerReadState.swift`
- A `submodules/TelegramCore/Sources/SyncCore/GhostBaseMessageAttribute.swift`
- M `submodules/TelegramCore/Sources/SyncCore/SyncCore_Namespaces.swift`
- M `submodules/TelegramCore/Sources/SyncCore/SyncCore_TelegramChannel.swift`
- M `submodules/TelegramCore/Sources/SyncCore/SyncCore_TelegramGroup.swift`
- M `submodules/TelegramCore/Sources/SyncCore/SyncCore_TelegramUser.swift`
- M `submodules/TelegramCore/Sources/SyncCore/SyncCore_TranslationMessageAttribute.swift`
- A `submodules/TelegramCore/Sources/TelegramEngine/AccountData/GhostBaseV10EPushProbeCore.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/AccountData/RegisterNotificationToken.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/AdMessages.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/ApplyMaxReadIndexInteractively.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/ChatList.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/DeleteMessages.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/DeleteMessagesInteractively.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/EarliestUnseenPersonalMentionMessage.swift`
- A `submodules/TelegramCore/Sources/TelegramEngine/Messages/LocalSavedTagsLifecycle.swift`
- A `submodules/TelegramCore/Sources/TelegramEngine/Messages/LocalSavedTagsOperations.swift`
- A `submodules/TelegramCore/Sources/TelegramEngine/Messages/LocalSavedTagsService.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkMessageContentAsConsumedInteractively.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/MessageReadStats.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/ReplyThreadHistory.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/Stories.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/Transcription.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Messages/Translate.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Payments/StarGifts.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Payments/Stars.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Payments/TelegramEnginePayments.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Peers/AdPeers.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Peers/ChannelMembers.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Peers/ChatListFiltering.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Peers/RemovePeerChat.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Peers/TelegramEnginePeers.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Privacy/BlockedPeers.swift`
- M `submodules/TelegramCore/Sources/TelegramEngine/Privacy/BlockedPeersContext.swift`
- M `submodules/TelegramCore/Sources/UpdatePeers.swift`
- M `submodules/TelegramCore/Sources/Utils/CanSendMessagesToPeer.swift`
- A `submodules/TelegramCore/Sources/Utils/JerkgramPerformanceDiagnostics.swift`
- A `submodules/TelegramCore/Sources/Utils/JerkgramSponsoredContentPolicy.swift`

</details>

<details><summary>TelegramPresentationData · 4</summary>

- A `submodules/TelegramPresentationData/Sources/JerkgramResearchStrings.swift`
- A `submodules/TelegramPresentationData/Sources/JerkgramStrings.swift`
- M `submodules/TelegramPresentationData/Sources/PresentationTheme.swift`
- M `submodules/TelegramPresentationData/Sources/Resources/PresentationResourcesItemList.swift`

</details>

<details><summary>TelegramUI · 33</summary>

- M `submodules/TelegramUI/BUILD`
- A `submodules/TelegramUI/Images.xcassets/Jerkgram/Contents.json`
- A `submodules/TelegramUI/Images.xcassets/Jerkgram/Settings/Airplane.imageset/Airplane_0.svg`
- A `submodules/TelegramUI/Images.xcassets/Jerkgram/Settings/Airplane.imageset/Contents.json`
- A `submodules/TelegramUI/Images.xcassets/Jerkgram/Settings/Contents.json`
- M `submodules/TelegramUI/Sources/AccountContext.swift`
- M `submodules/TelegramUI/Sources/AppDelegate.swift`
- M `submodules/TelegramUI/Sources/ChatController.swift`
- M `submodules/TelegramUI/Sources/ChatControllerContentData.swift`
- M `submodules/TelegramUI/Sources/ChatControllerForwardMessages.swift`
- M `submodules/TelegramUI/Sources/ChatControllerNode.swift`
- M `submodules/TelegramUI/Sources/ChatControllerUpdateSearch.swift`
- M `submodules/TelegramUI/Sources/ChatHistoryEntriesForView.swift`
- M `submodules/TelegramUI/Sources/ChatHistoryListNode.swift`
- M `submodules/TelegramUI/Sources/ChatHistoryViewForLocation.swift`
- M `submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift`
- M `submodules/TelegramUI/Sources/ChatInterfaceStateInputPanels.swift`
- M `submodules/TelegramUI/Sources/ChatInterfaceTitlePanelNodes.swift`
- M `submodules/TelegramUI/Sources/ChatPinnedMessageTitlePanelNode.swift`
- M `submodules/TelegramUI/Sources/ChatSearchTitleAccessoryPanelNode.swift`
- M `submodules/TelegramUI/Sources/ChatTagSearchInputPanelNode.swift`
- A `submodules/TelegramUI/Sources/GhostBaseV10EPushProbe.swift`
- A `submodules/TelegramUI/Sources/JerkgramExcludedChatInputPanelNode.swift`
- A `submodules/TelegramUI/Sources/JerkgramProfileAppearanceController.swift`
- A `submodules/TelegramUI/Sources/JerkgramSavedTagsController.swift`
- M `submodules/TelegramUI/Sources/OpenUrl.swift`
- M `submodules/TelegramUI/Sources/OverlayAudioPlayerControllerNode.swift`
- M `submodules/TelegramUI/Sources/OverlayAudioPlayerControlsNode.swift`
- M `submodules/TelegramUI/Sources/SharedAccountContext.swift`
- M `submodules/TelegramUI/Sources/SharedMediaPlayer.swift`
- M `submodules/TelegramUI/Sources/SharedWakeupManager.swift`
- M `submodules/TelegramUI/Sources/TelegramRootController.swift`
- M `submodules/TelegramUI/Sources/TextLinkHandling.swift`

</details>

<details><summary>TelegramUI / Calls · 1</summary>

- M `submodules/TelegramUI/Components/Calls/CallScreen/Sources/PrivateCallScreen.swift`

</details>

<details><summary>TelegramUI / Chat · 26</summary>

- M `submodules/TelegramUI/Components/Chat/ChatHistoryListViewBackend/Sources/CoreListChatHistoryBackend.swift`
- M `submodules/TelegramUI/Components/Chat/ChatInstantVideoMessageDurationNode/Sources/ChatInstantVideoMessageDurationNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageAnimatedStickerItemNode/Sources/ChatMessageAnimatedStickerItemNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode/Sources/StringForMessageTimestampStatus.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageInstantVideoItemNode/Sources/ChatMessageInstantVideoItemNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageInteractiveInstantVideoNode/Sources/ChatMessageInteractiveInstantVideoNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageInteractiveMediaNode/Sources/ChatMessageInteractiveMediaNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageItemImpl/Sources/ChatMessageItemImpl.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessagePollBubbleContentNode/Sources/ChatMessagePollBubbleContentNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageReactionsFooterContentNode/Sources/ChatMessageReactionsFooterContentNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageReplyInfoNode/Sources/ChatMessageReplyInfoNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageRichDataBubbleContentNode/Sources/ChatMessageRichDataBubbleContentNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageSelectionInputPanelNode/Sources/ChatMessageSelectionInputPanelNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageShareButton/Sources/ChatMessageShareButton.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageStickerItemNode/Sources/ChatMessageStickerItemNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatMessageTextBubbleContentNode/Sources/ChatMessageTextBubbleContentNode.swift`
- M `submodules/TelegramUI/Components/Chat/ChatSearchNavigationContentNode/BUILD`
- M `submodules/TelegramUI/Components/Chat/ChatSearchNavigationContentNode/Sources/ChatSearchNavigationContentNode.swift`
- A `submodules/TelegramUI/Components/Chat/ChatSearchNavigationContentNode/Sources/JerkgramTimeMachineController.swift`
- M `submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/ChatTextInputPanelNode.swift`
- M `submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift`
- M `submodules/TelegramUI/Sources/Chat/ChatControllerMediaRecording.swift`
- M `submodules/TelegramUI/Sources/Chat/ChatControllerOpenViewOnceMediaMessage.swift`
- M `submodules/TelegramUI/Sources/Chat/UpdateChatPresentationInterfaceState.swift`

</details>

<details><summary>TelegramUI / ChatTitleView · 1</summary>

- M `submodules/TelegramUI/Components/ChatTitleView/Sources/ChatTitleView.swift`

</details>

<details><summary>TelegramUI / EmojiStatusSelectionComponent · 1</summary>

- M `submodules/TelegramUI/Components/EmojiStatusSelectionComponent/Sources/EmojiStatusSelectionComponent.swift`

</details>

<details><summary>TelegramUI / Gifts · 6</summary>

- M `submodules/TelegramUI/Components/Gifts/GiftItemComponent/Sources/GiftItemComponent.swift`
- M `submodules/TelegramUI/Components/Gifts/GiftOptionsScreen/Sources/GiftOptionsScreen.swift`
- M `submodules/TelegramUI/Components/Gifts/GiftStoreScreen/Sources/BalanceComponent.swift`
- M `submodules/TelegramUI/Components/Gifts/GiftStoreScreen/Sources/GiftStoreScreen.swift`
- M `submodules/TelegramUI/Components/Gifts/GiftViewScreen/Sources/GiftPagerComponent.swift`
- M `submodules/TelegramUI/Components/Gifts/GiftViewScreen/Sources/GiftViewScreen.swift`

</details>

<details><summary>TelegramUI / PeerInfo · 29</summary>

- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoCoverComponent/Sources/PeerInfoCoverComponent.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoPaneNode/Sources/PeerInfoPaneNode.swift`
- A `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/GhostBaseProfileFullscreenBackground.swift`
- A `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/GhostBaseProfileReportPaneNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/ListItems/PeerInfoScreenCommentItem.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/ListItems/PeerInfoScreenInfoItem.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/ListItems/PeerInfoScreenLabeledValueItem.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/ListItems/PeerInfoScreenMemberItem.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/Panes/PeerInfoGroupsInCommonPaneNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/Panes/PeerInfoListPaneNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/Panes/PeerInfoMembersPane.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoAvatarTransformContainerNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoData.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderMultiLineTextFieldNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoHeaderSingleLineTextFieldNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoMembers.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoPaneContainerNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoProfileItems.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenItemSectionContainerNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenMultilineInputtem.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenOpenPeerInfoContextMenu.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenSettingsActions.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoSettingsItems.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/Sources/GiftsListView.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/Sources/PeerInfoGiftsPaneNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/Sources/PeerInfoStoryPaneNode.swift`
- M `submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/Sources/PeerInfoVisualMediaPaneNode.swift`

</details>

<details><summary>TelegramUI / Settings · 3</summary>

- M `submodules/TelegramUI/Components/Settings/PeerNameColorScreen/Sources/UserApperanceScreen.swift`
- M `submodules/TelegramUI/Components/Settings/WallpaperGridScreen/Sources/ThemeColorsGridController.swift`
- M `submodules/TelegramUI/Components/Settings/WallpaperGridScreen/Sources/ThemeGridController.swift`

</details>

<details><summary>TelegramUI / Stars · 3</summary>

- M `submodules/TelegramUI/Components/Stars/StarsBalanceOverlayComponent/Sources/StarsBalanceOverlayComponent.swift`
- M `submodules/TelegramUI/Components/Stars/StarsTransactionsScreen/Sources/StarsBalanceComponent.swift`
- M `submodules/TelegramUI/Components/Stars/StarsTransactionsScreen/Sources/StarsTransactionsScreen.swift`

</details>

<details><summary>TelegramUI / StorageUsageScreen · 1</summary>

- M `submodules/TelegramUI/Components/StorageUsageScreen/Sources/StorageUsageScreen.swift`

</details>

<details><summary>TelegramUI / Stories · 3</summary>

- M `submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemContentComponent.swift`
- M `submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerComponent.swift`
- M `submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerViewSendMessage.swift`

</details>

<details><summary>TelegramUI / TextProcessingScreen · 2</summary>

- M `submodules/TelegramUI/Components/TextProcessingScreen/Sources/TextProcessingScreen.swift`
- M `submodules/TelegramUI/Components/TextProcessingScreen/Sources/TextProcessingTranslateContentComponent.swift`

</details>

<details><summary>TelegramUI / TranslateHeaderPanelComponent · 1</summary>

- M `submodules/TelegramUI/Components/TranslateHeaderPanelComponent/Sources/ChatTranslationPanelNode.swift`

</details>

<details><summary>TelegramUI / VideoMessageCameraScreen · 1</summary>

- M `submodules/TelegramUI/Components/VideoMessageCameraScreen/Sources/VideoMessageCameraScreen.swift`

</details>

<details><summary>TelegramUI / Wallet · 1</summary>

- M `submodules/TelegramUI/Components/Wallet/WalletScreen/Sources/WalletScreen.swift`

</details>

<details><summary>TelegramUniversalVideoContent · 2</summary>

- M `submodules/TelegramUniversalVideoContent/Sources/NativeVideoContent.swift`
- M `submodules/TelegramUniversalVideoContent/Sources/UniversalVideoContentManager.swift`

</details>

<details><summary>TranslateUI · 2</summary>

- M `submodules/TranslateUI/Sources/ChatTranslation.swift`
- M `submodules/TranslateUI/Sources/Translate.swift`

</details>

<details><summary>WidgetItems · 1</summary>

- M `submodules/WidgetItems/Sources/WidgetItems.swift`

</details>

<details><summary>openssl · 1</summary>

- M `submodules/openssl/BUILD`

</details>
