# Phase 5E — Профиль, материалы и локальная внешность

Runtime `52211eac1241ae06c453ef2d061794a4249d1e93`, от `52ee003c3c753f8635ad92cb98089a8ca0d70a6b`. Принятый эталон продукта — Build 183. Тег `next/phase-5ad-device-baseline` указывает на протестированную IPA `450764f783faa2ab8839ebbdbda6a1dbb91e4c26`.

## Замечания ревью

| Пункт | Результат и источник | Открытая проверка |
| --- | --- | --- |
| E-01 | `PeerInfoScreen` сочетает callbacks появления контроллера и hierarchy узла. `NavigationContainer` вызывает их при push/pop и интерактивных переходах. `activeAccountContexts` переключает только primary `Account`, logout обнуляет privacy snapshot. `MetaDisposable` и поколения отсекают поздние callbacks. Уход освобождает наблюдение внешности, системных настроек и материал. | Отменённый swipe, прозрачные root-presentations и switch/logout на устройстве. Прозрачная презентация может сохранять исходный экран видимым. |
| E-02 | `JerkgramSettingsPage.privacyProjection` выделяет только флаги конкретной страницы до `distinctUntilChanged` и построения ItemList. Состояние `nil` отдельно. Для retention отслеживается наличие privacy, а сама политика приходит своим сигналом. | Смена аккаунта при открытых вложенных Settings. |
| E-03 | Build 183 скрывал номер в локальном редакторе и передавал номер в штатный confirmation notice. `settingsItems` теперь передаёт `•••` в `Settings_CheckPhoneNumberTitle` и `Settings_KeepPhoneNumber` при включённом скрытии. Ссылки, смена номера и существующая обработка `validatePhoneNumber` сохранены. | Локализация, VoiceOver и действия обоих вариантов предупреждения на iPhone. |
| E-04 | `displayIdentifier` форматирует CloudUser/CloudGroup как десятичный ID, CloudChannel как `-100` + сырой ID для канала и супергруппы, как в Build 183. Служебные namespaces пропускаются. Нативное меню копирует значение строки. | Проверить буфер обмена на iPhone. |
| E-05 | `JerkgramProfileMetadata` содержит те же 44 точки, что `4d214e60` (2013–2024). За границами оценка отсутствует. `CachedUserData.peerStatusSettings.registrationDate` имеет приоритет, строка оценки явно помечает её происхождение. | Сверить отображение серверной даты и оценки в RU/EN. |
| E-06 | `testAllProfileFlagsMigrateOnceForFreshAndExistingRecords` проверяет пять профильных флагов и отдельный флаг материала. Проверены старая и новая записи, production/testing, supplementary без записи и повторный bootstrap. `testLocalAppearanceKeepsBuild183FieldsThroughColorEdit` читает legacy wire fixture настоящим Postbox и повторно открывает изменённую запись. | Нативная транзакция на iOS и серверный сценарий смены аккаунтов. |
| E-07 | Проверены прямые imports/BUILD dependencies для AvatarNode, PeerInfoScreen, SettingsUI, PeerNameColorScreen и TelegramCore. `TelegramCoreTestsLib` включает XCTest glob. Проверены `EnginePeer.user`, `PeerColor.preset`, `TelegramUser.withUpdated...`, `applicationSpecificPreferencesKey`, типы и операторы сигналов, ветки штатного и локального apply. | Полный iOS type-check и UIKit runtime. |

## Сопоставление реализаций

| Поверхность | Telegram `24638bc6` | Build 183 `4d214e60` | Ghostgram `2a6b0827` | Next |
| --- | --- | --- | --- | --- |
| Материал и профильный фон | `PeerInfoHeaderNode` размещает `PeerInfoCoverComponent` внутри нативного баннера. Аватар загружается через `AvatarNode`. | `GhostBaseProfileFullscreenBackground`, `GhostBaseGlass` и профильный runtime добавляли полноэкранный фон, кэши и инвалидировали собственные представления. | `GGProfileHeaderDecor.applyBackground` хранит один декор при header и снимает при отключении. `GGAnimatedBackgrounds.fileURL` вызывается на пути применения. | Один ресурс на видимый профиль, штатное декодированное изображение, размер нативного cover. При выключении, LPM, Reduce Transparency, фоне и наличии нативного cover материал снимается. Свои фоновые задачи и постоянный кэш отсутствуют. |
| Локальная внешность | `UserAppearanceScreen.applySettings` и нативные операции TelegramEngine сохраняют серверный вид. | `JerkgramLocalAppearanceStore` владел account state, проекцией цвета/emoji и таймером expiry. | `GGAppearanceTheme` вычисляет производные темы. В адресно проверенном коде нет доказательства эквивалентной per-account проекции цветов и expiry. | Нативный редактор имеет отдельный локальный режим; нет Gift context и серверной записи. `JerkgramLocalAppearanceSettings` читает прежний ключ `0x4A470004`. Сохранение проверяет record, peer, environment, авторизацию, актуальный Local Premium и исходную запись внутри транзакции. `PeerInfoScreen` проецирует цвета только в собственный header. |
| Анимация и video outputs | `UniversalVideoNode` и `UniversalVideoContentManager` уже владеют нативным декодированием и playback. | Дополнительные sample-buffer outputs и `JerkgramSettingsPlaybackSession` обслуживали аватар/фон. | `GGProfileHeaderDecor` владеет отдельным loop-view. `GGAnimatedBackgrounds` конвертирует импортированные анимации. | Активны штатное видео аватара и существующие эффекты аудио/звонков. Следующий video-срез должен проверить раздачу кадров одного нативного источника и независимый detach видимого output перед включением отдельного проекторного пути. |

Выбранный материал использует уже полученное изображение и одну UIKit-композицию. В layout добавлено только присоединение view при создании/замене native cover. Нативный баннер имеет холст высотой 2000 pt, поэтому материал ограничен фактической геометрией `PeerInfoCoverComponent.View`. Расход GPU, совпадение Glass и поведение сворачивания ещё предстоит проверить.

Local editor сохраняет preset-цвета имени и профиля и emoji для фона имени/профиля. Независимый emoji status, expiry, отдельное выключение локальных цветов и проекция в другие доказанные потребители остаются открытыми. Существующие значения emoji status переживают правку цветов. Build 183 artwork, app icons, видеобэкдроп и остальные поверхности Glass сохраняются в backlog.

## Фактические проверки

- `bash tools/jerkgram-next/scripts/test-postbox-persistence.sh --docker` → 16/16 XCTest, Swift 6.2.1 Linux. Production `Coding.swift`, `PreferencesEntry` и production declarations. Host-транзакция работает через fixture, iOS Postbox runtime проверяется отдельно.
- Swift parser с `-warnings-as-errors` → 15 Swift-файлов. Контроллер Settings прошёл адресный type-check с production SwiftSignalKit и временными UIKit API fixtures.
- `git diff --check` и `bash -n tools/jerkgram-next/scripts/test-postbox-persistence.sh` прошли. CI и сборка IPA не запускались.

На устройстве проверить push/pop и отменённый swipe, смену аккаунта, logout, повторное открытие профиля и локального редактора, фон/возврат, LPM и Reduce Transparency, а также нативный профиль с собственным cover. Сравнить обычный режим и LPM с контрольной IPA и Build 183. Visual Parity и производительность этого среза открыты.
