# Первый запуск Next на iPhone — Postbox trap после авторизации

## Доказательство причины

Исходный IPA из [Performance Gate 46874742598](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46874742598) построен из `f08522fae8b8344fb27c80042bf893732b822f51`. SHA-256 IPA `caaaae80620576ee7d17679ede6d92dfd3274723c006ea5c6e3557bb179684cd` совпал с манифестом CI. Проверка CRC архива прошла. UUID обоих фреймворков совпали с crash log. Postbox — `218882DE-88FE-30A5-8045-5FA8E7C0EED0`, TelegramCore — `CC1852CC-9542-3C0F-B3BA-EE51E401BBAB`.

Символы строк вырезаны из артефакта. Адреса разрешены по дескрипторам conformance в `__swift5_proto`, relative witness offsets, dyld binds и ветвлениям ARM64. `__TEXT` имеет vmaddr 0.

| Образ и кадр | Что подтверждает исходный Mach-O |
| --- | --- |
| Postbox `0x271e08` | `brk #1`. Дескриптор `_AdaptedPostboxEncoder: Encoder` по `0x3cd170` связывает witness `0x271e08` с импортом `Encoder.singleValueContainer()` по `0x43e208`. |
| Postbox `0x272d78`, `0x2723e0` | Возврат из generic `KeyedEncodingContainerProtocol.encode(_:forKey:)`. Witness `0x272d64` связан с requirement по `0x43e398`, затем вызывает тело по `0x27216c`. |
| TelegramCore `0x27db34`, `0x27dc0c` | `JerkgramPrivacySettings.encode(to:)`. Дескриптор `0xc3afc0` ведёт к witness `0x27dbf8`, вызывающему реализацию `0x27da20`. |
| TelegramCore `0x275488`, `0x275750` | `StoredJerkgramPrivacy.encode(to:)`. Дескриптор `0xc3a820` ведёт к witness `0x275728`, вызывающему реализацию `0x2752ec`. |

Цепочка исходников в SHA сборки проходит через authorized ветку `Account.swift`, `JerkgramAccountPrivacy.bootstrap/write`, `PreferencesEntry.init`, `PostboxEncoder.encode(_:forKey:)` и адаптер `KeyedContainer.encode<T>`. Синтезированный `Dictionary<String, Bool>.encode(to:)` вызывает generic keyed encode для значения, затем `Bool.encode(to:)` запрашивает single-value container. В этом слое Postbox он реализован через `preconditionFailure()`. Swift 6.2.1 Linux с исходниками этого же кодека воспроизвёл trap при записи старой privacy-записи с Safe Login.

## Адресная проверка записей Postbox

| Запись | Результат |
| --- | --- |
| Privacy и pending Safe Login | Privacy хранит переопределения двумя массивами строк и Boost как keyed String. Адрес записи, record ID, peer ID, environment, Safe Login и миграционные флаги сохранены. Старый пустой словарь читается как defaults без обращения к `allKeys`. Непустой старый словарь обрывал запись. Pending intent уже состоит из поддерживаемых keyed scalar. |
| Archive retention | Исходная схема с raw-value enum падала при сериализации даже у defaults. Теперь account policy кодируется строками, а overrides — массивом keyed записей с optional capture/history/media. Легаси `retention.json` продолжает читаться отдельным путём. |
| Archive events и ItemCache metadata | Kind и omission кодируются keyed String, stable ID — точным keyed Int64 с обратной проверкой UInt32. JSONL сохраняет те же поля и представление их значений. Ревизии, счётчик байт и маркер миграции используют keyed Int64 внутри объекта. Event keys, диапазоны чтения, форматы импорта и файловые операции сохранены. |
| Порядок папок | Старый вызов `nestedUnkeyedContainer(forKey:)` падал при чтении допустимой записи. Чтение через keyed `decode([Int32].self, forKey:)` совместимо с предыдущими байтами и использует существующую нормализацию. |
| Sponsored, visual balances, Bot Inbox, Saved Tags | Проверены поддерживаемые keyed поля. Saved Tags сохраняет memberships через свой кодек таблицы, а в PreferencesEntry записывает keyed Int64 revision. Visual balances, Bot Inbox, Safe Login intent и revision прошли production round-trip. Sponsored — один keyed Bool, для него уже существует `JerkgramSponsoredContentTests`. |
| Остальные изменённые маршруты Postbox | Пагинация ItemCache переносит готовый `CodableEntry.data`. Материалы медиа кодируются штатным `PostboxCoding` через `encodeRootObject`. Bot Inbox использует штатный путь вставки Telegram messages. |

Локальный прогон использовал `PreferencesEntry.swift`, `CodableEntry`, `PostboxEncoder/Decoder` и настоящие `AdaptedPostboxEncoder/Decoder`, с Linux-адаптацией описания MemoryBuffer и платформенных вспомогательных вызовов. Swift 6.2.1, `-O -warnings-as-errors`. Старая privacy, retention, archive, скаляр ItemCache и чтение папок завершились trap (код 132). Исправленные схемы прошли round-trip, включая все overrides и download modes, legacy defaults, retention, deletion/edit с UInt32.max, v1 bucket и JSONL, старую запись порядка папок, pending Safe Login, Bot Inbox и visual balances. Пять новых методов XCTest для кодека выполнены на Linux, все прошли. Добавлен отдельный XCTest для авторизованного bootstrap в настоящей транзакции с проверкой record и environment. Для этого теста требуется среда TelegramCore iOS. Проверка повторного входа на устройстве остаётся открытой.

## Compatibility dylib

В оригинальном IPA ровно по одной `FilePickerFix.dylib` и `sideloadKeychainFix.dylib`, обе в `Payload/Telegram.app/Frameworks/`. В основном Mach-O ровно по одной `LC_LOAD_DYLIB` с `@executable_path/Frameworks/<имя>`. SHA-256 извлечённых dylib совпадают с манифестом подписанной упаковки. Закреплённые SHA-256 входных assets совпадают с байтами dylib из локального Stable Build 183.

У каждой arm64 dylib совпадают UUID, размеры и хэши всех 18 секций, `LC_ID_DYLIB` и команды загрузки зависимостей со Stable Build 183. Подписанные файлы целиком имеют другие SHA-256. Сравнение секций выполнено без модификации подписи.

Crash log перечисляет те же UUID для файлов в Frameworks и корне приложения. В исходном IPA корневых копий нет. Дублирование возникло между оригинальным артефактом и установленным приложением. Для атрибуции установщику нужен экземпляр IPA после переподписания или его лог. Упаковка и обе compatibility dylib сохранены.
