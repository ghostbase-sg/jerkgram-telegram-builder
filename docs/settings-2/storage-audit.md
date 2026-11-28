# Settings 2.0: аудит хранения и переноса

Дата: 2026-11-27. Только статический аудит; продуктовые файлы и данные не изменялись.

Проверенный материализованный исходник: `../analytics-v3-source-13.2` (read-only). Builder: `analytics-v3-13.2`, согласованная база `aaf28bd` / remote-equivalent `d5c7f6f3`, Jerkgram 1.2.1 Build 184, upstream Telegram 13.2 `24638bc69bd083981b178dd1e7f921eebbf7fc46`. Эти идентификаторы задают контекст аудита, а не результат новой сборки.

Все ссылки вида `submodules/...:строка` ниже относятся к материализованному исходнику, ссылки `scripts/...` — к builder. Номера строк относятся к исходнику до Settings2-патчей. P0 — безусловный блокер с критической потерей/раскрытием; P1 — существенная потеря данных либо нарушение обещанной семантики; P2 — ограничение/некорректная обработка, требующая исправления. Подтверждённого P0 в пределах этого статического аудита нет.

## Реальная карта хранения

| Данные | Физический корень и изоляция | Доказательство |
|---|---|---|
| Канонические события: удаление, редактирование, recoveredMedia metadata; модель также допускает profile/presence/gift/personalChannel | sandbox Documents/Jerkgram/accounts/<accountPeerId>/events.jsonl; производный events.index.jsonl | JerkgramCore/Sources/JerkgramStore.swift:685–705,751–753; JerkgramModels.swift:45–92 |
| Индекс Time Machine | Тот же account directory; индекс перестраиваемый, не самостоятельная резервная копия | JerkgramStore.swift:202–209,698 |
| Retention в действующем UI/runtime | UserDefaults `jerkgram.retention.account.<accountPeerId>`, in-memory snapshot по accountPeerId | JerkgramRetention.swift:220–252,308–316 |
| Retention JSON helper | Documents/Jerkgram/accounts/<accountPeerId>/retention.json, если используется JerkgramRetentionStore; это НЕ актуальный путь записи настройки экрана | JerkgramRetention.swift:139–181; SettingsUI/Sources/Jerkgram/JerkgramDataAndBackupController.swift:159–164 |
| Реальные сохранённые медиа | <account.basePath>/postbox/media/ghostbase-deleted-media/<chat_namespace_message>/<resource>.<ext>; отдельные копии файлов | TelegramCore/Sources/Account/Account.swift:307; Postbox/Sources/Postbox.swift:4924; TelegramCore/Sources/PendingMessages/EnqueueMessage.swift:844–870,918–989 |
| Новый Observer / Profile History | <account.basePath>/jerkgram-profile-history/history-v2.sqlite (+ WAL/SHM); SQLCipher, ключ передаётся из account encryptionParameters | TelegramCore/Sources/JerkgramProfileObserver.swift:62–78,327–328; JerkgramProfileHistoryStore.swift:50–52,163–173 |
| Старый Observer | Application Support/Jerkgram/ProfileTimeMachine/observer-v1.sqlite; читается мигратором, оригинал сохраняется | JerkgramProfileObserver.swift:84–90 |
| Переносимые настройки | Scoped UserDefaults с fallback к legacy global; список ключей ограничен allowlist | SettingsUI/Sources/Jerkgram/JerkgramArchiveFlowController.swift:24–100 |

AccountPeerId — ключ JSONL, policy и части настроек; физический Telegram account path — ключ MediaBox/Observer. Это разные пространства хранения. Не следует считать всё лежащим в Documents/Jerkgram. Legacy media toggles и native retention limits читаются из глобальных UserDefaults, поэтому физическая изоляция файлов не означает изоляцию всех политик.

## Подтверждённые проблемы

### P1 — архив не переносит уникальные recovered media и новый Observer

Действующий export `jerkgramPresentArchiveExport` создаёт ровно три payload: settings.json, retention.json, events.json (ArchiveFlowController.swift:164–197). Он не копирует `ghostbase-deleted-media`, Postbox media descriptors, Observer SQLCipher tables или visit state. Наличие enum-компонентов profileHistory/presenceHistory/recoveredMediaMetadata (JerkgramArchiveV2.swift:22–32) не означает их экспорт.

Delete capture создаёт recoveredMedia event только с `mediaKind` и `itemCount`, без mediaRelativePath/mediaByteCount (State/Sync/StateReplay+Messages.swift:395–407; второй путь:518 и далее). Native копия появляется только из уже полностью скачанного ресурса (EnqueueMessage.swift:968–984), асинхронно (1029–1037). Metadata event не доказывает, что байты сохранены. Canonical media budget таких событий не видит (JerkgramRetention.swift:362–368).

Следствие: после чистой установки и входа в тот же аккаунт архив может восстановить события/часть настроек, но не уникальные удалённые медиа и не новое наблюдение профилей. Нельзя обозначать текущую операцию как полную резервную копию Jerkgram. SQLCipher DB дополнительно исключается из системного backup (JerkgramProfileHistoryStore.swift:150–153). Копирование зашифрованного DB без безопасной логической выгрузки и восстановления ключа не решает перенос; auth/session keys добавлять в архив нельзя.

Минимальный следующий шаг: явно описать текущий объём переноса в UI, собрать реальную статистику по каждому корню. Реализацию нового переноса media/Observer согласовать отдельно после аудита (требование §11); не добавлять её скрыто в редизайн.

### P1 — Forever/Unlimited экрана не управляют фактическими медиа

UI меняет accountPolicy.historyDuration/mediaByteLimit через JerkgramRetentionRuntime (DataAndBackupController.swift:169–182). Native `GhostBaseDeletedMediaCache.cleanupIfNeeded` вместо этой policy читает глобальные `jerkgram.Messages.DeletedMediaRetentionDays` / `DeletedMediaCacheLimit`, с независимыми defaults 30 дней / 1 GiB (EnqueueMessage.swift:1075–1083). Отрицательные legacy values означают бессрочность/отсутствие лимита (1100–1102,1122); canonical `.forever` / `.unlimited` дают nil (JerkgramRetention.swift:20–21,49–50).

Следствие: Forever+Unlimited в новом разделе сохраняют canonical события при manual cleanup, но native media всё ещё могут удаляться через 30 дней или при 1 GiB, если legacy значения не менялись. Реального моста между двумя политиками в исследованных вызовах нет. File age — modificationDate, которое обновляется при повторном resolve (EnqueueMessage.swift:960–965), а не observedAt события. Общий static lastCleanupTimestamp (841–842,1067–1073) также подавляет cleanup другого account mediaBox до пяти минут.

Минимальный патч после согласования: единый account-aware resolver политики для native медиа и canonical cleanup, точная миграция существующих legacy values без изменения defaults, отрицательных sentinel и пользовательских значений; per-account throttle. Проверить Forever/Unlimited вместе и по отдельности.

### P1 — ручная очистка игнорирует индивидуальный срок чата

`cleanupPlan` принимает одну policy, не configuration; экран передаёт `configuration.accountPolicy` для всех событий (DataAndBackupController.swift:208–214; JerkgramRetention.swift:338–351). Capture учитывает overrides (`effectivePolicy`, 123–135,286–290), cleanup — нет. Чат с Forever при account=30d теряет старые canonical события; чат с 7d при account=Forever их не очищает.

Минимальный патч: рассчитывать истечение по effectivePolicy конкретного chatPeerId; заранее определить существующую семантику account media budget и per-chat budget, не подменять её новой. Не удалять событие лишь потому, что сейчас выключен capture. Defaults сохранить.

### P1 — очистка/импорт не образуют общую транзакцию с capture

Очистка читает snapshot, затем отдельно заменяет весь canonical store (DataAndBackupController.swift:208–222). Import transaction аналогично читает существующие events и позже вызывает replace (JerkgramArchiveTransaction.swift:65–90). Lock JSONL защищает отдельные вызовы, а не полную read-modify-write операцию (JerkgramStore.swift:137–154,182–209). Capture может append между чтением и replace; новый event будет затёрт. Повторные cleanup/export/import не блокируются общим operation gate на текущем экране (DataAndBackupController.swift:185–224). Импорт не flush/quiesce recorder перед merge; export flush есть (ArchiveFlowController.swift:164).

Кроме того, `applyCleanup` сначала удаляет media files с подавлением ошибок и только потом заменяет events (JerkgramRetention.swift:400–428). Ошибка замены оставляет прежние ссылки на уже удалённые файлы; ошибки удаления дают orphan files и неверную статистику. Для текущих native files эта ветка обычно не выполняется из-за отсутствующих mediaRelativePath; дефект относится к импортированным/будущим событиям с реальными путями.

Минимальный патч: общий coordinator операций конкретного аккаунта, атомарная mutation store на той же сериализации, что append; пауза/flush capture и drain после commit. Сначала commit metadata и durable cleanup journal, затем удаление с обработкой ошибок/повтором; не удалять уникальные байты до безопасного commit. UI показывает реальную длительность, результат и обновляет статистику.

### P1 — действующий импорт не валидирует retention account и исходную версию manifest

Вызов из экрана идёт в public `jerkgramPresentArchiveImport` (DataAndBackupController.swift:188), а не в private multi-account picker. Public flow находит account в manifest (ArchiveFlowController.swift:400–403), затем передаёт validator **новый** JerkgramArchiveManifestV2 с version=2 (411–417; init: JerkgramArchiveV2.swift:75–77). Исходная schemaVersion теряется. Перед чтением descriptor files ещё не выполнена validateRelativePath descriptors (405–411); ZIP entry paths проверяются отдельно.

Event и settings account проверяет transaction (JerkgramArchiveTransaction.swift:75–76,91–94). Но retention сохраняется отдельным `JerkgramRetentionRuntime.save(retention)` после transaction, без сравнения retention.accountPeerId с текущим account (ArchiveFlowController.swift:454–463). Подготовленный архив аккаунта A может нести retention аккаунта B и изменить policy B; также это сохранение не входит в rollback transaction. В private flow есть правильные account checks и передача incomingRetention (561–563,585–594), но текущая кнопка его не вызывает.

Минимальный патч: валидировать настоящий manifest до доступа к payload, account IDs всех трёх decoded компонентов до любой записи; передавать retention в существующую transaction API. Не переключаться без проверки на private picker: в нём отдельные UI/threading и lifecycle отличия.

### P2 — лимит архива проверяется после распаковки/чтения

Public import ограничивает число ZIP entries и проверяет lexical paths, затем полностью unzip (ArchiveFlowController.swift:379–391), читает Data, затем проверяет размер/хеш (405–417; JerkgramArchiveV2.swift:127–139). Заявленный предел 2 GiB не ограничивает фактическую распаковку и предварительное выделение памяти; undeclared ZIP entries не попадают в payloads dictionary и потому не выявляются validator. Проверка symlink/file type и confinement каждого извлечённого файла в этом flow явно не видна; поведение SSZipArchive требует отдельного runtime/library теста, нельзя утверждать exploit без него.

Минимальный патч: preflight entry type/size/count и declared set, streaming extraction с реальным byte budget, проверка resolved containment и regular files до чтения. Проверки целостности не являются доказательством происхождения архива: SHA256 защищает от повреждения, не от намеренной модификации.

### P2 — старые форматы и вложенные дубликаты

V1 codec существует (SettingsUI/Sources/Jerkgram/JerkgramArchive.swift:74–112), V1 migrator helper существует (JerkgramArchiveV2.swift:147+), но public import требует ZIP с manifest и тремя V2 paths. Нет dispatch к V1 decoder/migrator в действующем flow. Поддержку старого формата в UI считать неподтверждённой/неподключённой, а не работающей по наличию helper.

Повторный импорт корректного одинакового V2 архива идемпотентен по eventId и полному равенству события (JerkgramArchiveTransaction.swift:33–38,71–85). **Важное уточнение:** неизменяемый existingById действительно не учитывает более ранний event внутри incoming loop, однако это не приводит к сохранению дубликатов в JSONL: replaceAtomically заранее проверяет Set и бросает duplicateEvent (JerkgramStore.swift:185–190). Такой некорректный архив ошибочно классифицируется как несколько new, затем импорт падает с best-effort rollback; конфликты внутри incoming не классифицируются заранее. Rollback подавляет собственные ошибки и не устойчив к завершению процесса (transaction:104–118).

Минимальный патч: preflight всех incoming IDs с mutable map, отдельная обработка identical duplicate/conflict, тест повторного импорта. Для V1 — реальные fixtures исторических export и явный version dispatcher; crash-safe перенос требует отдельного дизайна, не обещать атомарность нескольких файлов по названию API.

## Обычный кэш Telegram: что доказано

Сохранённые файлы являются отдельными `copyItem`, а не ссылками на обычный resource cache (EnqueueMessage.swift:981–984). Поэтому удаление обычного complete resource после успешного копирования само по себе не удаляет retained copy. Ресурс, который ещё не был полностью загружен, копировать нечего; race перед async preserve остаётся runtime проверкой.

Исследованная нативная category cleanup удаляет resource IDs и только дополнительные каталоги cache/animation-cache/short-cache; ghostbase-deleted-media в списке отсутствует (TelegramEngine/Resources/CollectCacheUsageStats.swift:378–407). MediaBox legacy other-usage перечисляет верхний уровень без спуска в каталоги (Postbox/Sources/MediaBox.swift:1650–1666), а removeOtherCachedResources вызывает POSIX unlink (1773), который не удаляет directory с retained media. Эти пути не доказывают recursive purge retained copies. Native auto retention имеет собственное удаление (EnqueueMessage.swift:1115–1129), независимо от обычного кэша.

Вывод ограничен исследованными путями: гарантировать отсутствие потерь при всех вариантах штатной очистки, миграции, logout или iOS eviction без device test нельзя. Требуется device matrix «загрузить → удалить → дождаться preserve → очистить категории/всё/other → открыть/portable reply», плюс preserve/clear race. Не считать нахождение каталога внутри mediaBox доказательством его удаления обычной очисткой.

## Исторический контекст Build 118–123

Локальный git содержит `4ea428f4` (проверено cat-file). `git show 4ea428f4:scripts/jerkgram_v12g_build118_core1_payload/JerkgramStore.swift` подтверждает исходный account-root, events.jsonl/events.index.jsonl (строки исторической версии:670–685), Documents/Jerkgram capture root (701–703). Historical storage payload уже содержит Forever/Unlimited и defaults 30d/1GiB. Текущий materialized store расширен batch/index/capture buffering логикой; историческую версию нельзя использовать как описание всех современных данных.

В builder сохранились Build119–123 apply/test references. Конкретный Build122 patch `scripts/apply_jerkgram_v12k_build122_settings_release1.py:391+` вводит retention transaction store и marker BUILD122_ARCHIVE_EXACT_ACCOUNTS1. Нынешний core API это содержит, но public UI flow всё ещё сохраняет retention снаружи transaction. Sticker/edit-caption/release recovery overlays последующих билдов сами по себе не подтверждают восстановление media bytes архивом. Проверка здесь — история исходников, а не воспроизведение каждой исторической IPA.

## Границы проверки и следующий gate

В окружении не найдены `swift` и `xcodebuild` (command lookup), нет iOS runtime/device session. Сборки, push, фактический экспорт/импорт, изменения пользовательских данных и исполнение cleanup не выполнялись. Отчёт — статические подтверждения вызовов/путей; восстановление на чистой установке, SQLCipher/WAL roundtrip, disk-full/crash rollback и конкурентный capture не объявляются прошедшими.

Перед обещанием работоспособного переноса нужны: fixtures V1/V2, повторный импорт/duplicate/conflict, wrong account/version/hash/path/oversize rejection без записи, failure injection между стадиями, concurrent capture и очистка с per-chat Forever, реальные медиа после очистки Telegram. Отдельно утвердить объём будущего archive media/Observer. Сначала безопасно устранить P1 при сохранении существующих defaults; новый механизм backup в рамках одного UI-редизайна не вводить.
