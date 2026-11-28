# Jerkgram Next — Phase 1A

28 ноября 2026. Рабочий каталог `/home/pixi/Projects/Jerkgram/iOS/_chatgpt-work/iOS DEV/jerkgram-next/foundation`, ветка `next/foundation`. Текущий коммит определяется через `git rev-parse HEAD`.

## Что оставила Work-сессия

| Контрольная точка | SHA |
| --- | --- |
| Official Telegram-iOS 13.2 | `24638bc69bd083981b178dd1e7f921eebbf7fc46` |
| Импорт дерева Build 183, прямой потомок Official SHA | `ef12d097965160c57969db72a3949a506daabceb` |
| Direct-source workflow, правила, индекс и упаковка | `323f6faeb129d72236dbd28c5cb300180a867781` |
| Jerkgram-iOS, публичный тег `v1.2.0` | `35662291f5b805d51cbe991a6ebb0117b53016d1` |
| Builder Build 183, успешный run `43516752691` | `636decefd426586118c0a06de03d2d3c2cc24cde` |
| Ghostgram, инженерный референс | `2a6b08272b7da893f88986846022bafd0727df89` |

История исследования в `../../phase-0-architectural-reset`. Локальный каталог `../../release-1.2.0/source` содержит развёрнутый Build 183 поверх checkout Official Telegram. Публичный тег зафиксирован в `../../release-1.2.0/PUBLICATION-NOTES.md`. Отдельные локальные клоны публичного репозитория Jerkgram-iOS и Ghostgram в обследованном пространстве не обнаружены.

## Сверка Codex на Arch Linux

- Загружена полная история Official Telegram вплоть до закреплённого SHA. Shallow-граница снята, доступны оба родителя официального merge-коммита и 32 804 достижимых upstream-коммита. Прямое родство импорта и проверка связности Git подтверждены.
- На Work HEAD сверены все 52 283 записи `../../release-1.2.0/runner-manifest.json`, включая SHA-256 и размеры 52 246 файлов, цели 37 симлинков и файловые режимы. Отсутствующих и отличающихся записей 0. Все 14 дополнительных путей принадлежали коммиту сборочной обвязки. SHA-256 манифеста `d7db2e01f60736d5eb2c06af9cb22b334fdd1043e16397e6fa7c91bff1746809`. Дополнение `AGENTS.md` в дальнейшем checkout является изменением документации после импорта.
- В исходном коммите 121 добавление, 243 изменения и одно удаление. Git modes путей вне submodules соответствуют манифесту. 12 upstream gitlinks и `.gitmodules` сохранены. Публичный снимок раскрывает содержимое gitlinks, а foundation восстанавливает его из закреплённых checkout. `tools/jerkgram-next/dependencies.json` фиксирует 21 раскрытый LFS-файл wallet-engine, а также SHA-256 до и после подготовки `rules_apple`. Именно эти два submodule ожидаемо отображаются как modified.
- `prepare.py --source-sha` проверил checkout, dependency pins, подготовленные файлы и обе библиотеки упаковки. Обратная проверка применимости `rules-apple-unsigned.patch` прошла.
- Генератор конфигурации проверен в одноразовом каталоге с синтетическими API inputs. Получены правильные module declaration, bundle ID, API assignments и настройки Bazel и подписи.
- Workflow прочитан как YAML, его shell-блоки прошли `bash -n`, Python-скрипты разобраны через AST. Проверены ручной триггер, закреплённые Actions и соответствие Bazel-флагов локальному Build 183 builder. Команда и входы приведены в `AGENTS.md`.
- `verify_ipa.py` прошёл на опубликованной IPA с SHA-256 `4c520eb3cf8cade914903a1cdc08f54c7b0dc73c8916dbec6361bfe8f76254f1`. Проверены приложение, шесть extensions, XML entitlements и Mach-O load commands обеих compatibility dylib.

## Приёмка Phase 1A

На Arch выполнены проверки исходников и эталонного артефакта. Для завершения нужен первый direct-source прогон из чистого checkout на ARM64 macOS 27 с Xcode 27.1, Bazel 9.2.0 и проектными API inputs. Проверить результат `package_jg13.py` и `verify_ipa.py` на новой IPA. Зафиксировать точный source SHA, runner, факт компиляции, SHA-256 кандидата и результаты сравнения с Build 183. Прогон в GitHub требует отдельного разрешения. Переход к Phase 1B ожидает эту приёмку.
