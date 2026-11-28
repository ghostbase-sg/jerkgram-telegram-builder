# Phase 4 · Проверка протокола capture

Проверяем прежние три кандидата на одном контракте: операция replay и durable intent согласованы, повтор узнаёт стабильный ID и неизменяемый payload, ack удаляет intent только после сохранения истории, отсутствующее медиа не удаляет событие. Эта проверка развивает [Architecture V2](../../ARCHITECTURE_V2.md).

## Граница Postbox

- `AccountStateManager` вызывает replayer из `postbox.transaction`. `replayFinalState` выполняет verified prepass, content operations, затем state advance в одном контексте. В Build 183, в `applyDeleteMessagesWithGlobalIds` и `applyDeleteMessages` политика проверяется через `allSatisfy` на весь набор. Fixture показывает требование к политике на каждом сообщении. Поведение Foundation на устройстве здесь не воспроизводилось. [AccountStateManager.swift](../../submodules/TelegramCore/Sources/State/AccountStateManager.swift#L625) · [StateReplay.swift](../../submodules/TelegramCore/Sources/State/Sync/StateReplay.swift#L134) · [StateReplay+Messages.swift](https://github.com/ghostbase-sg/jerkgram-telegram-builder/blob/4d214e60f35b639264acbb43b8f9f98dbbbbbe39/submodules/TelegramCore/Sources/State/Sync/StateReplay+Messages.swift#L366)
- Текущий `JerkgramCaptureRecorder.record` создаёт случайный event ID и передаёт запись в асинхронную очередь. Такой ID годится для отдельной записи, но повтор replay сам по себе не воспроизводит прежнюю идентичность. У постановки capture и message mutation разные точки подтверждения. [JerkgramStore.swift](https://github.com/ghostbase-sg/jerkgram-telegram-builder/blob/4d214e60f35b639264acbb43b8f9f98dbbbbbe39/submodules/JerkgramCore/Sources/JerkgramStore.swift#L825)
- У `Transaction` уже есть `operationLogAddEntry` и `operationLogRemoveEntry`. `PeerOperationLogTable` пишет сериализованный payload и индекс очереди внутри того же `ValueBox`. Для экспериментального outbox достаточно отдельного тега, версионированного bounded payload с owner identity и существующей merged view. Порядковые индексы operation log не являются стабильным event ID. Для долгоживущего запроса истории отдельная таблица в том же Postbox потенциально подходит лучше. Существующая регистрация `LocalSavedTagsTable` показывает этот путь. [Transaction](../../submodules/Postbox/Sources/Postbox.swift#L996) · [Operation log write](../../submodules/Postbox/Sources/PeerOperationLogTable.swift#L138) · [LocalSavedTagsTable registration](https://github.com/ghostbase-sg/jerkgram-telegram-builder/blob/4d214e60f35b639264acbb43b8f9f98dbbbbbe39/submodules/Postbox/Sources/Postbox.swift#L2174)
- При успешной транзакции такая запись может коммититься вместе с mutation и replay cursor. Отказ требует отдельного опыта на реальном Postbox. `SqliteValueBox.begin` и `commit` возвращают `Void`. В обычном release-режиме `checkTransactionResult` логирует ошибку и использует `assert`. Strict mode вызывает `preconditionFailure` и предназначен для NSE. `PostboxImpl.internalTransaction` после возврата из `commit` публикует state и запускает `afterCommit`, поскольку API не возвращает ему статус. Успешное завершение closure или callback само по себе не доказательство durability при `SQLITE_FULL`, lock или I/O error. [SqliteValueBox.swift](../../submodules/Postbox/Sources/SqliteValueBox.swift#L13) · [Postbox.swift](../../submodules/Postbox/Sources/Postbox.swift#L3506)

## Общий fixture и результаты

```sh
python3 -B -m unittest discover -s tools/jerkgram-next/tests -p test_storage_protocol.py -v
```

| Модель в fixture | Точка commit и recovery |
|---|---|
| Same transaction | SQLite-суррогат коммитит synthetic replay mutation и canonical event одной транзакцией. Отдельного ack нет, повтор проверяет payload. |
| SQLite outbox | Source transaction фиксирует mutation и intent. Отдельная SQLite-транзакция коммитит history. Повтор после потери ack сверяет persisted event, затем удаляет intent. |
| Journal outbox | Source transaction такая же. Файловый sink пишет делимитированный frame и вызывает `fsync` до ack. Открытие удаляет незавершённый хвост и проверяет сохранённые записи. |

7 тестов, 25 прогонов по моделям и сценариям прошли на Python 3.14.10 и SQLite 3.54.1. Покрыты смешанный batch, идемпотентный replay, потерянный ack, rollback mutation + intent, повтор после прерванной записи в sink, `ENOSPC`, отсутствующее медиа, одинаковые message IDs в изолированных аккаунтах и конфликт payload под тем же ID. Ограничение `PRAGMA max_page_count` отдельно вызвало реальный `SQLITE_FULL` в SQLite-суррогате. Журнальный тест оставляет реальный незавершённый хвост и восстанавливает прежнюю запись и pending intent при открытии. Другие отказы инъецированы.

В этом прогоне не использовались настоящий Postbox, SQLCipher, пользовательские файлы, многопроцессный доступ или внезапное отключение питания. Файловая модель упрощена до одного writer, читает компактный журнал целиком и не реализует compaction. `fsync` и усечение хвоста здесь показывают порядок операций. Стоимость исполнения и гарантия целостности производственного файла не измерялись. [Исполняемые fixtures](../../tools/jerkgram-next/tests/test_storage_protocol.py)

## Gate для Postbox-прототипа

В отдельном тестовом Postbox записать mutation + минимальный capture intent с известной идентичностью в одной транзакции, закрыть и открыть базу, проверить обе записи и replay cursor. На той же синтетике проверить abort до commit, поломку commit, отсутствие ack, повтор и competing writer. Для отказов нужен подтверждаемый путь из результата native transaction или чтение после повторного открытия с проверкой целостности и состояния. Только после этого сравнить стоимость Postbox canonical table и двух outbox sinks. Реальные пользовательские данные и runtime replay на этом этапе не менялись.
