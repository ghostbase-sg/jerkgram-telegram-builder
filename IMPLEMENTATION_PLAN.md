# План реконструкции — 22 зоны

Build 183 и оценка кандидата 185 остаются в соседнем [Foundation](../foundation/FEATURE_INVENTORY.md). Ghostgram закреплён на `2a6b08272b7da893f88986846022bafd0727df89`. «Не подтверждён» означает ограничение имеющегося обзора. Где указан только путь Ghostgram, он подтверждает наличие точки исследования, а не реализацию или скорость. Дальнейшие зоны здесь спроектированы, реализация ограничена первым срезом.

## Общий критерий приёмки каждой из 22 зон

**Visual Parity и Functional Parity обязательны.** Для затронутых поверхностей сравнить Build 183 / Jerkgram 1.2.0 и Next на одинаковом устройстве, iOS, данных, теме и настройках. Проверять иконки, ресурсы, композицию, шрифты, размеры, отступы, цвета, анимации, переходы, Glass и оформление профиля. Прогнать одинаковую навигацию, сценарии, визуальные переключатели и состояния. Для невизуального компонента перечислить затронутых UI consumers и подтвердить их паритет. Для motion сверять кадры на реальной скорости и подписывать результаты проверки.

Намеренное отклонение или снижение качества эффекта требует согласования владельца. Добавить финальные Settings 2 в матрицу после их утверждения. Компиляция, функциональные проверки, визуальная приёмка и замеры нагрузки записываются раздельно.

| Зона | Official → Jerkgram 183 → Ghostgram | Next: владелец, цена и критерий приёмки | Статус |
|---|---|---|---|
| S01 Account | Native Account/Context → глобальная UI-проекция → ранняя загрузка GGAccountHooks, процессный registry | Нативный record/Postbox; явный preauth, process, env и target. Нулевые постоянные observers вне потребителя. Проверить cold, switch, logout и поздний callback. | Первый Postbox consumer |
| S02 Ghost | Native read/presence → разрозненные gates → GhostPolicy, точное содержание Phase 0 частично | Заменить типизированными решениями на границах native операций; off сохраняет RPC и локальный статус. Проверить thread, secret, exceptions и App Group. | Проект |
| S03 Replay | Native transaction → tombstone и allSatisfy → GGAntiDeleteCapture и deferred index | Сохранить replayer, заменить capture. Один snapshot на batch, typed per-item intents, off без дополнительного capture I/O. Проверить mixed/retry. | Модели контрактов |
| S04 Archive | Native Postbox/MediaBox → JSONL/index/cache → ItemCache/hard-link и inbox drain-before-apply | Сравнить три commit схемы, отделить media, index и readers. Проверить падения, полноту, bounds и accounts. | Синтетические fixtures |
| S05 Blocked | Native blocklist → scoped prefs и общая revision → GhostBlockedUsers, остальное не подтверждено | Аккаунт владеет одним снимком для UI; выключенный фильтр не запускает собственный loader. Native tags остаются. Проверить counters, invalidation, logout. | Проект |
| S06 Bots | Native auth/state → backfill и diagnostics → эквивалент не подтверждён | Native transport и cancellable bot-only backfill; live progress отдельно. Проверить reset, late events и replay. | Проект |
| S07 Portable | Native enqueue/media permissions → собственные трансформации → GGAntiDeleteReplyQuote | Чистые data transforms при действии; типы и разрешения на нативных границах. Проверить отсутствующее медиа, UTF-16, Secret и view-once. | Проект |
| S08 Settings | Native ItemList → монолит 183 → GGSettingsStore/MenuRegistry | Экран владеет ограниченными bindings, сохраняет core state в native store. Закрытие освобождает subscriptions. Проверить импорт, accessibility и switch. | Native toggle в первом срезе |
| S09 Glass | Native theme → общая visual revision → GGAppearanceTheme | Surface-local invalidation и system accessibility/LPM. Off без пользовательских effect layers. Проверить кадры и темы. | Проект |
| S10 Profile | Native PeerInfo/video → распределённый backdrop → GGAnimatedBackgrounds/GGProfileDecor | Заменить glue на видимый scene lease, сохранить production visual contract. Проверить освобождение при hide, reuse, LPM и switch. | Проект |
| S11 Appearance | Native peer data → typed local appearance → GGAppearanceSnapshot | Повторно оценить typed schema 183; projection owner record, без записи серверного peer. Проверить expiry и stale generation. | Проект |
| S12 Premium | Native Wallet → master и local balances → GGLocalStars/GGStarsHooks | Развести visual override и серверные платежи. Почти нулевой off hot path. Совместимые числа и проверка RPC. | Проект |
| S13 Tags | Native reactions → отдельная Postbox tags table → аналог не подтверждён | Транзакционный storage и revision, проверить повторное использование прежней модели на fixtures. Paging только открытого UI. | Проект |
| S14 Translation | Native API → bounded admission/Apple → GGTranslateBeforeSending | Native route, bounded local jobs по owner и доказуемому согласованию. Без активного consumer нет дополнительной обработки. Проверить cancel и local-only. | Проект |
| S15 Folders | Native filters → scoped order/proposal → GGFoldersFeature и folder strip | Переиспользовать доказанный proposal contract, оставить native transaction. Проверить конкурентный server update и reset. | Проект |
| S16 Ads / Fetch | Native AdMessages/AdPeers/FetchV2 → Premium/projection и boost → совпавшие ads owners, отдельный GGTransferTuning | Ads: account Postbox и native requests, без Core-подписок, рекомендации сохраняются. Boost: позднее отдельный fetch-local policy. Проверить reopened surfaces, off, два аккаунта. | Ads реализован, macOS/iPhone pending |
| S17 Media | Native playback/calls → вторичные outputs → feature media hooks, фактический lifecycle не подтверждён | Сохранить decoder/call, общий с S10 узкий lease, освобождение эфемерных nodes. Проверить background/reuse/capture. | Проект |
| S18 Auth | Native login → Safe Login и bot UI → GhostAccounts, полный эквивалент не проверен | Pre-auth intent отдельно от authenticated flags. Native 2FA/cancel. Проверить смену records и сбой миграции. | Проект |
| S19 Observability | Native logging → telemetry и samples → due scheduler/diagnostic hooks | Отдельные consent, local sample и capture lifetime. Без opt-in работы нет. Проверить lifecycle, data retention, redaction. | Проект |
| S20 Extensions | Native extension entry points → group resolver и зеркала → GGNotificationServiceLaunch и GGSharedInbox | Typed scoped IPC только для нужных producers, bounded ack/retry. Проверить подписи, недоступный контейнер и повторный запуск. | Проект |
| S21 IPA | Official bundles → sideload dylib + six extensions → сопоставимый signing не подтверждён | Отдельные build identity/entitlement tests, сохранить требуемые функции после device parity. Runtime нагрузки вне своих точек нет. | Проект |
| S22 Build | Bazel source → direct Foundation → небольшие feature targets и broad registry | Native pins, compile/test probe по владельцу, отдельный доверенный cache. Проверить labels/query, configured graph и потом измерять. | Локальный gate подготовлен |

Порядок после приёмки первого компонента определяется [стратегией](RECONSTRUCTION_STRATEGY.md) и storage gate. Доказательства сравниваются послойно. CI, device performance и скрытые legacy-сценарии остаются открытыми.
