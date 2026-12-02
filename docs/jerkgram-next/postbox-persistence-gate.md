# Next persistence compatibility gate

Запуск из checkout Next с уже загруженным образом `swift:6.2.1-noble`.

```bash
bash tools/jerkgram-next/scripts/test-postbox-persistence.sh --docker
```

Команда компилирует ARM/host-независимые части production Postbox и Next через Swift 6.2.1 с `-O -warnings-as-errors`. Checkout монтируется read-only. Контейнер запускается без сети и без UIKit, Xcode, credentials, IPA или общей Bazel сборки. Нужны Docker и Python 3.10+ на хосте. Без флага `--docker` скрипт использует локальные Swift и Clang.

Источники кодека — `PreferencesEntry.swift`, `Coding.swift`, `Utils/Encoder` и `Utils/Decoder`. Swift-декларации моделей берутся из текущего checkout. Политики и privacy bootstrap компилируются целыми файлами. Выборки из файлов со связанными Apple-only кодом генерируются при запуске. У Bot Inbox меняется только видимость типа для доступа теста. Старый `codec-probe/Models.swift` содержал статический снимок типов, урезанный до полей и части методов. Снимок для текущего gate больше не нужен.

| Маршрут | Покрытие |
| --- | --- |
| `PreferencesEntry` | Privacy settings, pending Safe Login, defaults предыдущей схемы, все overrides и download modes, retention, порядок папок, visual balances, sponsored settings, Bot Inbox progress, Saved Tags revision. |
| `CodableEntry` | Удаление, история правок, данные и идентичность событий, legacy archive bucket, счётчик/маркер, переоткрытие готовых байтов ItemCache, JSONL. |
| Бинарные строки Saved Tags | Production `LocalSavedTagsCodec` для определений и сообщений, truncation и owner mismatch. |
| Bootstrap | Настоящая production-логика поверх сохраняемых байтов. Safe Login в обоих состояниях, два аккаунта, повторное чтение с проверкой record/peer/environment, повторный bootstrap, миграционные флаги, supplementary read. |

Linux-адаптации затрагивают hex-описания буферов, логи и сборку C-хэша, а iOS fixture заменяется хранилищем сырых байтов в памяти. Это покрытие сериализации и логики, а SQLCipher, настоящий Postbox на диске, media I/O, iOS queues и повторный вход на устройстве проверяются отдельно. Native media в архиве использует штатный Telegram `PostboxCoding` и не вводит собственный тип Postbox.

Порядок папок сохраняет ключ и формат Build 183. Допустимая запись по этому ключу — один внешний объект и один массив `Int32` из максимум 256 элементов, 1044 байта вместе с заголовками. Обе production точки чтения проверяют размеры, теги и длины до передачи данных в Postbox decoder. Повреждение, лишние поля и превышение размера отклоняются. Тесты покрывают допустимый максимум, несовместимый тег, заявленные большие и отрицательные длины, усечённый буфер и 257 элементов. Глобальный кодек Telegram сохраняется.

## iOS target

Bazel 9.2.0 `query` подтвердил, что `JerkgramPostboxPersistenceTests.swift` и `StateSyncFixture.swift` присутствуют в раскрытом `srcs` цели `//submodules/TelegramCore:TelegramCoreTestsLib`. Цепочка из раскрытых правил ведёт от `TelegramCoreTests` через `TelegramCoreTests.__internal__.__test_bundle` к этой библиотеке. Штатный XCTest target использует реальный `StateSyncFixture`. Оба сценария bootstrap добавлены в существующий filter и проверку логов focused probes.

Уже существующий [run 46262429476](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46262429476) подтвердил Xcode 27.1, динамический выбор совместимого iOS Simulator и формат аргументов pinned XCTest launcher. Сам тест тогда был пропущен после сбоя compile graph audit. На Arch Linux фактически скомпилирован и выполнен неизменённый исходник XCTest с host fixture. Сборка iOS test bundle и запуск на настоящем simulator остаются отдельной проверкой. Performance Gate собирает IPA по существующему workflow.
