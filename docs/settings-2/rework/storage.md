# Settings 2: хранилище после отклонённого Build 185

## Область и статус

Исходная точка — `artifacts/settings2/published-build185-source`, полностью подготовленные исходники опубликованного Build 185. Они не изменялись. Все изменения — отдельные исходники в `artifacts/settings2-rework/storage/after/`, пути относительно Telegram source root. Сборка, публикация, работа с пользовательской БД и очистка данных не выполнялись.

Это реализация и статический аудит, **не визуальная приёмка**. В этом окружении нет Swift/Xcode, iPhone и снимка БД владельца. Цифры около 760 МБ / 847 МБ получены из описания дефекта; они не используются как константы диаграммы и не считаются измеренными этим исследованием.

## Доказательство переиспользования оригинала

Прочитан целиком оригинальный `submodules/TelegramUI/Components/StorageUsageScreen/Sources/StorageUsageScreen.swift`, включая построение header/scrolling, категории, total, keep-duration/keep-size, clear request/commit и `StorageUsageClearProgressOverlayNode`. Также изучены `PieChartComponent.swift`, `StorageCategoriesComponent.swift`, `StorageCategoryItemCompoment.swift`, `StorageKeepSizeComponent.swift` и механизм ItemList/ListView.

| Оригинальный файл и компонент | Интеграция | Адаптация и причина |
|---|---|---|
| `.../StorageUsageScreen.swift`, блок построения chart/total/category | `PieChartComponent.swift`: `JerkgramStorageOverviewComponent` | Собрана связанная композиция original chart + AnimatedText total + categories/action, а не отдельная пустая диаграмма. Данные — локальные четыре категории, не Telegram cache stats. |
| `.../PieChartComponent.swift`, `PieChartComponent` | Overview `chart` | Полностью сохранены отрисовка сегментов, проценты, touch tooltip, переходы и оригинальные размеры кольца. Цвета исходной палитры: photos/files/avatars/misc. Данные ключи используются только для визуальных компонентов, не для API очистки. |
| `.../StorageUsageScreen.swift:1719–1759`, `AnimatedTextComponent` | Overview `total` | Тот же round/bold 20pt и разбиение числа/дроби/единицы для анимированного значения в центре. При выборе категорий центр и диаграмма показывают выбранный объём; при снятии всех — общий, как fallback оригинала. |
| `.../StorageCategoriesComponent.swift` | Overview `categories` | Оригинальные строки, colored check/legend, размеры и проценты. Добавлены optional actionTitle/actionEnabled с прежними defaults для исходного Telegram экрана. Для Jerkgram кнопка имеет точное название «Очистить истёкшие данные» без обещания удалить всё выбранное. |
| `.../StorageCategoryItemCompoment.swift`, `StorageCategoryItemComponent` | Original categories | Названия могут занимать несколько строк; высота вычисляется из измеренного текста и оригинальных отступов. Accessibility frame соответствует фактической высоте. Нет уменьшения шрифта ради длинного русского названия. |
| `.../StorageUsageScreen.swift:3628+`, `StorageUsageClearProgressOverlayNode`, `ClearCache.tgs` | Существующий `JerkgramStorageClearProgressView`, вызов из controller | Сохранён штатный overlay, blur, TGS, progress/text layout. Запускается на реальную retention-операцию, убирается сразу после её завершения, искусственных ожиданий нет. |
| `ItemListUI`, `ListViewItemNode` | `JerkgramStorageSettingsHeaderItem.swift` | Overview является настоящим первым list item. ItemList header принудительно имеет frame 56pt (`ItemListControllerNode.swift:908`); помещать в него интерактивный блок означало бы нарушить taps/scrolling. ListView теперь владеет геометрией и жестами всего контента. |
| `ItemListDisclosureItem`, `ItemListSwitchItem`, `ActionSheetCheckboxItem` | Account/per-chat policy, import/export actions | `.multilineDetailText` для значений; multiline title и whole-row action для переключателей. Выбор срока и лимита — нативный checkbox selector; per-chat selector поддерживает возврат к общей настройке, а не циклическую смену без возможности наследования. |

Исходный `StorageKeepSizeComponent` изучен, но его четыре значения зависят от диска и меняют `CacheStorageSettings.defaultCacheStorageLimitGigabytes`; подключать его к локальной политике с семью вариантами (включая 250/500 МБ и Unlimited) означало бы изменить согласованные значения/семантику. Поэтому используется существующий native checkbox selector с точными значениями Jerkgram. Peer/media/file cache panels также не включены: они собирают Telegram cache stats и связаны с `engine.resources.clearStorage`.

Сравнение на уровне состава: вместо Build185 «одноцветный pie без total + четыре дублирующих disclosure rows» теперь original multicolor ring/проценты/tooltip + center total + original category selectors/legend/size + native action block. Пояснение явно сообщает: selection влияет на диаграмму, очистка применяет retention ко всем локальным сообщениям/медиа; профильная история остаётся отдельно. Сравнение кадров со скриншотами оригинала пока **не выполнено** и обязательно перед визуальной приёмкой.

## Что реально измеряется

`JerkgramLocalStorageMeasurement.measure` вызывается только с фонового storage worker. Он считает логические размеры regular files, обходит symbolic links и помечает неполный результат при ошибке. Никакого SQL-запроса/чтения всей БД во время layout.

| Категория | Реальный корень/состав |
|---|---|
| Восстановленные медиа | `<mediaBasePath>/ghostbase-deleted-media` + canonical `Documents/Jerkgram/accounts/<accountPeerId>/media/` и `recovered-media/` (исправлена ошибочная классификация canonical media в «Другие»). |
| История сообщений | `Documents/Jerkgram/accounts/<accountPeerId>/events.jsonl`. |
| История профилей | `<account.basePath>/jerkgram-profile-history/`, включая SQLite, WAL/SHM и вспомогательные файлы. Дополнительно UI показывает отдельно database/journal/other sizes, чтобы отличать рост таблиц от WAL. |
| Другие данные | Остальные файлы canonical account directory, включая перестраиваемый `events.index.jsonl` и retention JSON, если он существует. |

Область — текущий аккаунт. Это не полный размер приложения/Telegram cache/системный disk usage. UserDefaults и старый глобальный observer вне указанных корней в диаграмму не включены: надёжного account-scoped размера этих совместно хранимых значений без чтения и разбора всей базы нет. Поэтому размер экспортированного архива может отличаться. Это поясняется рядом со статистикой; сканирование общих Telegram account directories не добавлялось.

## Почему профильная история может занимать 760 МБ

Подтверждены следующие механизмы в frozen `submodules/TelegramCore/Sources/JerkgramProfileHistoryStore.swift`:

1. `createSchema` (226–237): таблицы watched/events/presence_events/presence_current/legacy_sources/gaps и индексы. Это не только изменения имени/аватара. `observe` (283–316) сохраняет полное объединённое `next` состояние в каждом snapshot/enrichment и отдельно в watched.state. Одинаковая неизменившаяся observation пропускается (307), но изменившееся поле означает новую полную версию.
2. `observePresence` (361–377) пропускает одинаковые status/hidden, но сохраняет каждую их смену. Долгая активность многих наблюдаемых аккаунтов даёт неограниченный рост.
3. `migrateLegacy` (380–454): хранит исходный целый property-list blob в `legacy_sources.payload` для каждого нового fingerprint source key; одновременно нормализует отдельные entries в events/presence_events. Старый исходный blob сохраняется ради provenance и неизвестных исторических форматов. Изменяющийся растущий legacy source может оставлять несколько полных последовательных снимков. Одинаковый source key + fingerprint + payload не импортируется снова, нормализованные entries дедуплицируются по legacy_identity/occurrence. Поэтому нельзя назвать все эти байты случайными дублями и удалить их.
4. **Побочный рост при экспорте:** `archiveRecord` (816–827) при первом экспорте каждой immutable local row вызывает `archiveSaveMapping` (810–814). `archive_record_ids.source_record` содержит JSON-encoded полную запись, а не только identity/hash. В частности legacy_sources.payload ещё раз помещается внутрь source_record как encoded bytes. Экспорт сам увеличивает live SQLite. При следующем экспорте существующая mapping используется (818–819), поэтому это не безусловное полное удвоение на каждом нажатии: рост появляется для ещё не mapped строк и новых imported identities.
5. `PRAGMA journal_mode=WAL` (192–196), индексы и SQLCipher страницы занимают место сверх логического payload. UI считает также WAL/SHM. В этой реализации нет профильной retention/DELETE/VACUUM/явного checkpoint cleanup; close сохраняет WAL при проблеме checkpoint (257–264).
6. Старые legacy источники сохраняются мигратором. По `JerkgramProfileObserver.swift` старый observer находится в `Application Support/Jerkgram/ProfileTimeMachine/observer-v1.sqlite`; эти байты не равны account-local history-v2 и не следует суммировать их как одну БД.

Это доказывает возможные причины роста, **не распределение конкретных 760 МБ**. Архив 847 МБ содержит другие payload, logical observer pages и копии медиа; его zip/base64/JSON представление нельзя приравнять к physical SQLCipher database+WAL. Без fixture/БД владельца нельзя назвать число дублей, долю legacy snapshots или exact growth cause.

Дедупликация bookkeeping не внесена в визуальный patch: простое удаление source_record или отказ от archiveSaveMapping ломает same-install reimport, stable foreign-origin roundtrip либо конфликтную проверку. Требуется отдельная lossless миграция mapping (stable origin + digest/lookup), сохранение исходных импортированных записей и SQLCipher-тесты «export → own import → foreign import → re-export → repeated import», включая legacy references и interruption. Уникальная профильная история не удалялась для уменьшения числа на экране.

## Retention и очистка

Frozen `JerkgramCore/Sources/JerkgramRetention.swift` остаётся неизменным. Defaults: 30 дней / 1 GiB; Forever/Unlimited возвращают nil. Canonical `cleanupPlan(configuration:)` применяет effective per-chat duration и native media budget planner. Явный per-chat Forever/Unlimited защищён от restrictive account budget. `applyCleanup` сначала атомарно сохраняет canonical events, затем удаляет только больше не используемые media paths; shared references защищены.

Native media cleanup (`PendingMessages/EnqueueMessage.swift:1060–1211`) выполняется на media utility queue; auto-call throttled 300 секунд, manual-call bypasses throttle, использует текущую account policy/совместимость со старыми точными днями и bytes. Неизвестные folder layouts сохраняются, symlinks пропускаются. Политики account/chat и legacy custom limits не менялись.

Фактическая ручная кнопка очищает **canonical events + native preserved media**, но **не profile SQLCipher**. Это существенное ограничение исправлено в пояснении UI. Срок хранения истории на существующем экране не должен обещать очистку profiles. Для profiles пользовательская retention-политика не согласована; скрыто применять к ним message retention опасно для уникальных данных.

Cleanup, export и import используют общий `JerkgramLocalStorageOperations` lease. Повторная кнопка блокируется isCleaning/lease; overlay перехватывает ввод; после завершения обновляется измерение. Запись account/per-chat policy теперь также уважает lease. Очистка никогда не вызывает `engine.resources.clearStorage` и не использует выбор категорий как разрешение на удаление истории.

## Независимость медиа и перенос

`GhostBaseDeletedMediaCache.copy` в `PendingMessages/EnqueueMessage.swift:955–989` копирует **completed** original resource через FileManager.copyItem в отдельный retained destination. Это отдельный файл, а не hardlink в обычный resource cache. Незагруженный ресурс сохранить нечем; race до завершения async-preservation остаётся runtime gate. Доказательство отдельных копий не равно проверке всех сценариев logout/iOS eviction.

Frozen `JerkgramArchiveFlowController.swift:840–904` создаёт schema3 expanded archive: settings, retention, canonical events, logical observer pages, native media и same-account explicit canonical media references. Observer экспортируется через logical codec в `JerkgramProfileHistoryStore.swift:831–892`; сырая зашифрованная account DB/ключ SQLCipher не переносится. Portable settings allowlist исключает session/auth keys. Экспорт использует штатный iOS file picker.

Import dispatcher распознаёт schema3 (`ArchiveFlowController.swift:437`), retained older v2 validation остаётся в существующем потоке. Неподтверждённая совместимость с произвольным historical v1 не объявляется работающей. Проверяются version/account/path allowlist/regular-file/no-link/hash/count/byte limits (`915–978`, bounded zip). Canonical повторный импорт — merge by eventId; SQL immutable import — archive identity mapping и exact source_record conflict check (`ProfileHistoryStore.swift:913–960`); native files при existing destination принимаются только с тем же digest (`ArchiveFlowController.swift:1032–1037`).

Expanded import **аддитивный**, не единая crash-атомарная транзакция всех файлов: SQL откатывает свою часть, уже добавленные canonical history/media могут остаться (`ArchiveFlowController.swift:1054–1065`), UI сообщает повторить тот же архив. Существующая история не заменяется пустой БД при неудаче. Crash/disk-full/криптография/clean install и неизменность unique media после очистки Telegram требуют устройства/реальных native fixtures.

## Исторический контекст

`4ea428f4` / `scripts/jerkgram_v12g_build118_core1_payload/JerkgramStore.swift:670–685`: historical account-root и events.jsonl/events.index.jsonl. Тогдашний UI/policy уже содержал Forever/Unlimited. Это предыстория canonical event store, не доказательство нынешнего объёма profile SQLCipher. Актуальный frozen Build185 включает отдельный observer и расширенный archive3; старый отчёт `docs/settings-2/storage-audit.md` о непереносимых media/observer до expansion не описывает Build185.

## Проверка и ограничения

Статически проверены: изолированные source-relative файлы; нет записи в frozen source; реальные measured bytes для четырёх категорий; нет Telegram clearStorage в Jerkgram adapter/controller; retained cleanup paths/API сохранены; нет искусственной задержки; multiline disclosure/switches; selection отделён от deletion; display link освобождается при уходе из window и отключается по visible rect list item. Статические проверки не доказывают визуальный результат.

Перед приёмкой обязательны: светлая/тёмная тема, русский/английский, 320pt/широкий экран/safe insets, увеличенный системный текст, нулевое/одно/много категорий, tiny fractions, taps/VoiceOver, прокрутка с диаграммы и category rows, repeated opening/closing и RAM/display-link lifecycle. Для cleanup: реальные expire/unlimited/per-chat-forever, ошибка и повторный запуск, конфликт import/export. Для audit: отдельные DB/WAL bytes и SQL table/page totals на копии БД владельца; сверка archive inventory и повторного импорта. Screenshots/video/native compilation/device checks здесь **NOT RUN**. Ни Build185, ни эта исходниковая переработка не объявляются Stable или визуально принятыми.
