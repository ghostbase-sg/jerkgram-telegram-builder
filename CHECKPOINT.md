# Jerkgram Next — Reconstruction checkpoint

Рабочий каталог `/home/pixi/Projects/Jerkgram/iOS/_chatgpt-work/iOS DEV/jerkgram-next/reconstruction`, ветка `next/reconstruction`. База — Official Telegram 13.2 `24638bc69bd083981b178dd1e7f921eebbf7fc46`. Foundation `4d214e60f35b639264acbb43b8f9f98dbbbbbe39` и Redesign `fbc509897c76600da3ee68cc79593e7f6c5025be` сохранены. Незавершённые изменения 4A остались в отдельном checkout `../foundation`. Build 185 остаётся непроверенным кандидатом и не импортирован.

- Подход A и критерии ревью зафиксированы в [стратегии](RECONSTRUCTION_STRATEGY.md), [Architecture V2](ARCHITECTURE_V2.md) и [плане 22 зон](IMPLEMENTATION_PLAN.md).
- Первый срез S01/S16, коммит `8ac563e7040ae105215348fbe237d8497590b5fd`. Native Settings → Postbox авторизованного аккаунта → AdMessages и AdPeers. Платные размещения скрываются по настройке, рекомендации сохраняются. Применение происходит при следующем запросе или построении проекции. Уже открытый экран может потребовать обновления. Автоматический импорт legacy flags и связь с прежним Local Premium master отложены.
- Проверено на Arch ровно 11 Python-тестов: 4 статических проверки wiring и 7 тестов хранения (25 сценариев). Хранилище не выбрано, модели не заменяют настоящий Postbox. [Storage fixtures](docs/jerkgram-next/storage-protocol.md)
- Workflow probes `34e3aee6a409f5c06108b1c5f7b94cf664c6f6b9`. Локальный Bazel query подтвердил три метки и включение Swift XCTest. Разобраны YAML и Bash. Swift XCTest, Xcode-компиляция, устройство и измерения пока не выполнены. CI и push не запускались. [Probes](docs/jerkgram-next/reconstruction-probes.md)

При следующем разрешённом запуске закрыть приёмку текущего среза: compile probes, XCTest, два аккаунта с разными значениями, отсутствие paid entries при сохранении рекомендаций, штатное поведение после выключения и поведение уже открытого экрана. Изменения следующих подсистем не начинались.

## First Reconstruction Compilation Gate — 28 ноября 2026

Проверенный исходный HEAD `f2bf495f6e70b3acd1d0cad1d495b9e2da4d5adc`. На отдельную ветку Builder `next/reconstruction-probes` опубликован CI SHA `5f85b9322163d4c441be9a3170cf5fa3dccc0f6a`. Изменён только экспериментальный workflow: лог должен содержать проход каждого из трёх методов `JerkgramSponsoredContentTests`. Нулевое число XCTest не даёт зелёную приёмку. Runtime не менялся. [Run 46173468756](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46173468756) · [Job 141066859115](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46173468756/job/141066859115)

- Preflight: литерал `0x4a47` найден только у новой настройки. `applicationSpecificPreferencesKey` даёт raw ID 20015; совпадение в StatisticsUI относится к идентификатору строки. Проверены Swift сигнатуры по исходникам, membership XCTest по предыдущему локальному Bazel query, синтаксис последнего workflow, simulator ARM64 label и передача `--test_filter` через `TESTBRIDGE_TEST_ONLY`. 11 локальных Python-тестов прошли. 15 новых blobs и 4 commits после публичного upstream просканированы на признаки credentials и signing materials, совпадений нет.
- Для simulator/library probes используется оригинальный `rules_apple` pin. Foundation patch меняет только device application/extension signing guards. Configured graph Xcode 27.1, компиляцию TelegramCore/SettingsUI, доступность требуемого runtime iOS Simulator 26.5 и исполнение XCTest подтверждает этот CI.
- Снимок на момент записи: Set up job — success, 1 с; checkout — выполнялся; toolchain/submodules, synthetic config, target query, compile, XCTest и post-checkout ожидали. Результатов компиляции и XCTest ещё нет. Следующий запрос — точный job `141066859115`, его timestamps и лог с тремя passed case records. По ошибке определить упавший шаг до любого повторного запуска.
- Остаток продуктовой приёмки: legacy migration, обновление уже открытого экрана, Local Premium, реальная изоляция двух аккаунтов и стоимость дополнительной операции Postbox в поиске. Полная IPA-сборка не запускалась.

## Compilation Gate Recovery

Первый [run 46173468756](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46173468756) завершился с exit 1 на подготовке зависимостей. Лог показывает успешные checkout всех 12 закреплённых SHA и последующий exit до начала загрузки Bazel. `tgcalls` был единственным URL, переданным через временный `git -c`. Тест в одноразовом локальном Git-репозитории воспроизвёл checkout правильного gitlink и последующий статус `-` без сохранённого URL. Сохранение URL в локальном Git config даёт штатный статус с пробелом для того же SHA.

- Исправление в `0d396af33af8c184e8a6742b6412f2541605c870`: URL зарегистрирован в локальном checkout, выводится полный recursive status. Проверка отклоняет пустой результат, uninitialized, wrong pin и conflict. YAML и каждый Bash-блок проверены. Runtime и gitlinks не менялись.
- Повторный [run 46174462193](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46174462193) запущен только на `next/reconstruction-probes`. При сохранении checkpoint выполнялся. Подтвердить отдельно компиляцию TelegramCore и SettingsUI и три записи passed для `JerkgramSponsoredContentTests`. Полная IPA-сборка не запускалась.
- Visual и Functional Parity обязательны во всех 22 зонах. Эталон — Build 183 / Jerkgram 1.2.0. Финальные Settings 2 добавляются после исправлений и приёмки владельцем. До этого кандидат не импортируется. Требования зафиксированы в AGENTS, архитектуре, стратегии и критериях плана, отдельный коммит `78cf3efee0`.

## Ускорение итераций — CI на паузе

По сообщению владельца, run 46174462193 успешно скомпилировал TelegramCore и SettingsUI за 3151 с (2851 Bazel actions). XCTest не стартовал без iOS Simulator 26.5. Запуск CI и публикации требуют отдельного разрешения. IPA не собиралась.

- Локально реализованы ранний runner preflight, persistent compile-only Bazel disk cache с ограничением размера, проверка границы synthetic graph, сравнение action keys и проверка фактических трёх XCTest без test-result cache. Linux fixture показала reuse результатов между запусками, промах при изменении входов и различие конфигураций. [Маршрут и измерения](docs/jerkgram-next/reconstruction-probes.md)
- Вынесена чистая sponsored policy с автономной Swift-проверкой того же production файла. Portable Swift 6.2.1 на Linux подтверждён независимым ревью Prompt 9, повторное локальное выполнение записано ниже. Native Engine Preservation закреплён в AGENTS и Architecture V2. CoreList и native rendering сохраняются, историческая глобальная диагностика остаётся вне горячих путей.
- Ещё нужны замеры на macOS: cold/warm на одном SHA, один source edit, cache hits, стабильность Swift action keys, суммарная стоимость с восстановлением и сохранением архива. Исполнение XCTest и availability runtime остаются отдельными gates. Ускорение в минутах не заявлено.


## Phase 5A — Runtime Reconstruction

Ветка `next/reconstruction`. База Prompt 9 сохранена в `46af7bad70`. Runtime и тесты — `aae4a6f8af32671933e1d9eb6bad508e3f14779b`. Целевой workflow — `0b050ab8804aadff40c7185bd4cbe46723f1c7b2`. [Границы, сравнение и приёмка Phase 5A](docs/jerkgram-next/phase-5a-runtime.md)

- S01: record/Postbox, peer и environment, bootstrap до менеджеров, атомарная миграция scoped legacy и отдельное pre-auth состояние. Аккаунт закрывает snapshot при logout. Данные без однозначного владельца требуют отдельного решения о совместимости.
- S02/S05: девять настроек Ghost Mode с нативными точками интеграции, Safe Login, отдельные фильтры истории и реакций в группах. Visual и Functional Parity с Build 183, phone-entry, полная маршрутизация расширений и счётчики остаются критериями приёмки. Нативный CoreList, выбор backend, серверный killswitch, unread-теги и рендеринг сохранены.
- Проверено локально: 37 исполняемых проверок Swift 6.2.1 в Linux-контейнере, parser для 28 изменённых Swift-файлов, YAML и вложенный Bash workflow, порядок preflight/save/test, `git diff --check`. XCTest написаны, ни они, ни iOS-компиляция и device-тесты пока не выполнялись.
- Workflow локально выбирает установленный runtime, создаёт и проверяет симулятор до checkout, передаёт его UDID в runner. Кэш синтетической библиотечной компиляции сохраняется до XCTest, при превышении 5 GiB выводятся подробности. Критерий на будущее — каждый из 5 XCTest явно присутствует в логе. Реальные cache hits, длительность и размер требуют измерения.
- Следующее действие после отдельного разрешения — опубликовать только целевую ветку и выполнить один объединённый gate TelegramCore / SettingsUI / TelegramUI и пять XCTest. Затем проверить матрицу S01/S02/S05 на устройстве. Полная IPA, push и CI в Phase 5A не запускались.

## Prompt 11 — Integration Gate

Runtime `b7b3a3fe8f3f13ca0fa47a330ae3925d0f78c5bc`. Safe Login заполняет отсутствующие значения, сохраняя scoped legacy и изоляцию testing. Bootstrap повторно проверяет авторизованного владельца внутри транзакции. Пагинация блокировок использует серверный offset, поэтому страница с дубликатами или без разрешённых peer rows способна продвинуть загрузку. После ожидания Postbox или поиска peer типинг и cloud read заново проверяют политику. Уже отправленный RPC отозвать нельзя. Global-only legacy по-прежнему требует однозначной атрибуции.

Builder, только `next/reconstruction-probes`. Опубликованный SHA `1431b65be9910ffe4c76c2fd754b365b50043e50`. Один push-triggered [run 46262429476](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46262429476) был `in_progress` на момент записи. Полная сборка IPA в workflow отсутствует.

Swift 6.2.1 на Linux выполнил 40 portable проверок и разобрал 8 изменённых Swift-файлов. Пинованный launcher проверен на синтетическом UDID и пропуске двух suites при помощи stub xctestrunner. В CI та же проверка использует UDID реально созданного и загруженного симулятора до компиляции. Новый cache namespace `jerkgram-reconstruction-synthetic-v2`, запись кэша до XCTest. YAML, shell и Git diff проверены локально.

Дальше проверить результат именно run `46262429476`, три compile targets, пять поимённых passing XCTest и состояние сохранения cache. Visual Parity, Functional Parity и Native Engine Preservation остаются критериями приёмки. Phase 5A ждёт iOS-проверки и продуктового тестирования на устройстве.

### Восстановление аудита compile graph

Run `46262429476` завершил Bazel aquery по трём целям и остановился на проверке входов из-за публичного `pip/_vendor/certifi/cacert.pem` в hermetic CPython. Компиляция и XCTest не начались. Классификатор допускает два конкретных внешних пути при совпадении SHA-256 и отсутствии пути среди outputs. Бандлы сверены с закреплённым CPython 3.11.14 ARM64 и wheel pip 24.0. Публичный Apple WWDR и профили проекта остаются материалами signing и блокируются в compile-only graph.

Локально прошли 15 Python-тестов, включая 4 regression-группы, проверка на фактических байтах бандлов и YAML/Bash. Полный macOS action graph проверяет повторный [run 46264036889](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46264036889), SHA `059368fc81433735c223b82d0e2f6ed9274e8c2a`, только `next/reconstruction-probes`. При записи run выполнялся. Runtime не менялся.

## Phase 5B — Storage & Message Reconstruction

Владелец исключил Time Machine из Next, включая интерфейс, поиск, индексы, настройки и ресурсы. Обновлены Architecture V2, AGENTS и Functional Parity. Legacy данные сохраняются. CI используется только для крупных контрольных точек по отдельному разрешению. Последнее подтверждённое падение по Certifi в run `46262429476` зафиксировано выше. Phase 5B не трогала проверку CI и не запускала workflow.

Runtime `f6189bddc7eb71152b182f9c127fe222030cb21c`: явные cloud deletions и edit history пишутся в Account Postbox, локальное медиа хранится в пределах бюджета. Добавлены чтение удалённых сообщений в конкретном чате, меню версий сообщения, Portable Reply и импорт текстовых событий из ZIP V2/JSONL. Legacy файл остаётся у пользователя. [Решение и границы хранения](docs/jerkgram-next/phase-5b-storage.md)

Проверено локально: 55 portable Swift checks (15 новых), 16 Swift-файлов прошли parser; 15 Python-тестов, включая имеющиеся сценарии протокола. Написан XCTest для записи в Postbox совместно с удалением и идемпотентности replay. iOS-компиляция, XCTest, IPA и проверки пользовательских данных не выполнялись.

Открыты: штатные удаления вне explicit replay, отображение tombstone в истории, per-chat overrides, история медиа за пределами текущего лимита, миграция нативных legacy attributes, полный backup/export и визуальная приёмка. Следующее продолжение Phase 5B — покрыть native подтверждения удаления и недостающие поверхности совместимости, затем проверять Postbox на устройстве при разрешённом большом gate.

### Phase 5B — основной контракт хранения

Коммит runtime `8670358108fa861ab8d8eca7f79f83eeb6f864cf`. По одной строке на событие в Account Postbox, префиксная пагинация и совместимое копирование прежних корзин без удаления источников. Проверен ItemCache этой ветки: хранение в SQL ValueBox, автоматического LRU нет. Поведение реального commit при дисковой ошибке остаётся открытым.

Добавлены сроки аккаунта и overrides чата, импорт локальной Build 183 политики, явная очистка просроченного, hard links для завершённых ресурсов, чтение старых blobs и файлов медиа, потоковый JSONL import/export и UI архива. События фиксируются при штатных подтверждениях и интерактивном удалении собственных сообщений. Удаления проецируются в загруженный диапазон истории чата. CoreList и нативный unread используют исходные Telegram entries. Полный текст правок доступен по версиям.

Linux Swift 6.2.1: 81 выполняемая проверка, включая сохранение файла свыше прежнего лимита и импорт 40 000 JSONL событий в ограниченных пакетах. Разобран 21 Swift-файл. Прошли 15 Python-тестов. XCTest пагинации на реальном Postbox добавлен, iOS-компиляция и XCTest не выполнялись.

По сообщению владельца, CI `46264036889` снова остановился на аудите графа до компиляции. Workflow оставлен вне этой работы. CI, публикация и IPA не запускались. Time Machine остаётся исключённой.

Phase 5B предварительно принята после независимого прогона 81 portable Swift-проверки. Оставшиеся ограничения вынесены в [общий backlog](BACKLOG.md).

## Phase 5C — Local Premium, Saved tags, Translation, Folders

Ветка `next/reconstruction`, база `e393cd328e4e6c9233ca0e1c7a6f10c944efc441`. Runtime `e5d1836302131f9aa3628a8535b5aac15f389890` подключает account-scoped Local Premium и локальные Stars/GRAM, совместимую таблицу и фильтр тегов Saved Messages, расширенный cloud и on-device перевод, локальную позицию All Chats. Подробности в [карте реализации](docs/jerkgram-next/phase-5c-product.md).

Локально Swift 6.2.1 выполнил 110/110 проверок, включая 29 новых. Синтаксический разбор прошли 50 изменённых Swift-файлов. XCTest с реальной Postbox подготовлен. iOS-компиляция, выполнение XCTest и приёмка на iPhone ожидают общего gate. CI, push и IPA отсутствуют в этом этапе. Settings 2 остаётся отдельным кандидатом, Time Machine исключена.

Следующая контрольная точка S12–S15 — целевая iOS-компиляция и XCTest по отдельному разрешению, затем сценарии Build 183 для проверки паритета. Незакрытые связи с профилем и загрузками, альтернативные поверхности перевода и ограничения архива перечислены в [backlog](BACKLOG.md).

## Phase 5D — Bot Inbox, сообщения и медиа

Ветка `next/reconstruction`, база `0fb52c9d5eb02c09b8bd3367b98cfd4d6b15dc8d`. Runtime `b82b655d757da0d2eab883bb70ea546db3ee1f04`. Подключены вход бота по токену, исходящие и Bot Inbox на штатном списке, ручное восстановление обычных сообщений личных чатов и групп. Portable Reply теперь работает с подписью к подходящему вложению. Выбранные параметры сохраняются при пересылке. FetchV2 применяет scoped Download Boost с Local Premium и нативными лимитами параллельности. Подключены эффекты аудиоплеера и аудиозвонка, объединение частичных транскрипций и штатная защита одноразовых сообщений при отправке и воспроизведении. [Карта Phase 5D](docs/jerkgram-next/phase-5d-runtime.md)

На Linux Swift 6.2.1 прошли 152/152 portable Swift-проверки, 42 из них новые. Swift parser прошли 36 изменённых файлов. Компиляция iOS и проверка на устройстве остаются открыты. В этой фазе CI, push и IPA не выполнялись. Штатный CoreList и сборочная инфраструктура не менялись.

Следующая общая контрольная точка после отдельного разрешения — iOS-компиляция и продуктовые сценарии двух аккаунтов, тестового бота, CDN и Low Power Mode. Остальные ограничения S06, S07, S16, S17 и предыдущих фаз собраны в [BACKLOG.md](BACKLOG.md). Time Machine исключена. Settings 2 остаётся отдельным кандидатом.

## Prompt 16 — экспериментальный Performance IPA

Phase 5D предварительно принята, подтверждены 152 portable Swift-проверки. Phase 5E и дальнейшая широкая реконструкция приостановлены до сравнения на физическом iPhone. Причина рывков Build 183 и эффект нового runtime экспериментально не установлены. Обновлены инженерный стандарт в [AGENTS.md](AGENTS.md), критерии Download Boost в [BACKLOG.md](BACKLOG.md) и [сценарий сравнения](docs/jerkgram-next/device-performance-gate.md).

Запущена одна сборка на Builder, ветка `next/reconstruction-performance`, SHA `7839809a0daab525180a28c44a8f68353f74ed26`. Run `46533002917`, попытка 1, на момент записи `in_progress`. Локальный checkout `../performance-ipa`. [GitHub Actions](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46533002917)

Использован Foundation source-native маршрут на `xcode-27`, ARM64 macOS 27, с обязательной проверкой Xcode 27.1, Bazel 9.2.0 по SHA-256, 12 gitlinks, Wallet LFS и подготовки `rules_apple`. Цель `//Telegram:Telegram`, `-c opt`, iOS arm64, версия 13.2 и build number 183. Сохраняются штатные CoreList и `ios_killswitch_disable_corelist_chat_backend`. Узкий упаковочный маршрут проверяет шесть расширений, два sideload dylib, entitlements и контрольную сумму ZIP. App ID `com.jerkgram.ios.next`, App Group `group.com.jerkgram.ios.next`, отдельная Keychain group без Team wildcard и собственная URL-схема `jerkgramnext`. Проверить эти идентификаторы после переподписи на iPhone. При успехе IPA и манифест SHA-256 появятся в артефакте Actions `Jerkgram-Build183-NEXT-PERF` на 7 дней.

В freeze вошёл runtime Phase 5A–5D без изменений относительно `63887a07650e8cdbc425b165a6c9907be01dc949`: account/privacy policy, фильтрация блокировок и sponsored, архив, история правок и Portable Reply, Local Premium, локальные теги, перевод, папки, Bot Inbox, Download Boost и медиа. Settings 2 и Time Machine отсутствуют. Отдельные probes и shared compile cache не использовались. До push проверены workflow и сценарии упаковки на синтетических plist, 12 gitlinks, хэши dylib и признаки приватных credentials в объектах публикации.

Следующий шаг после завершения run — при успехе скачать проверенный артефакт, переподписать с сохранением экспериментальных идентификаторов и выполнить протокол на iPhone. При падении зафиксировать первую точную ошибку и подготовить конкретное исправление. Если Next продолжит дёргаться, сравнить его с чистым pinned Telegram в сопоставимой release-конфигурации до расширения runtime.

### Локальное восстановление после run 46533002917

Run завершился на компиляции Postbox. Удалены семь ссылок на прежнюю глобальную политику тегов в Postbox. TelegramCore проверяет включение функции, авторизованный peer и среду внутри транзакции. Postbox проверяет принадлежность записей и ID сообщений, семантическая очистка остаётся независимой от переключателя. Сверка межмодульных вызовов также выявила недоступный инициализатор локального баланса на экране Stars и несовместимую с `-warnings-as-errors` передачу замыкания в DispatchQueue. Оба исправления сохраняют прежнее поведение.

Локально прошли 152 portable Swift-проверки, 3 проверки реального адаптера очереди с `-warnings-as-errors` и синтаксический разбор 113 изменённых Swift-файлов. Проверено 18 прямых зависимостей Bazel, объявления затронутых публичных API и владельцы вызовов Saved Tags. iOS-компиляция и XCTest остаются открытыми.

Исправление на `next/reconstruction` — `2f5d28d2f3e4845734b609a55eb482b366096412`, на локальной `next/reconstruction-performance` — `222693bfaf66e3c8cd844e281360a81ae02c7192`. Ветка Builder остаётся на SHA запущенной сборки. Push и повторный CI не выполнялись.

### Повторная экспериментальная IPA

По отдельному разрешению запущен один Performance Gate на `next/reconstruction-performance`. Run `46570793348`, попытка 1, при регистрации `in_progress`. SHA CI `0bb299c27291995c59266dc6dda737d420f7a5bf` — пустой коммит с маркером запуска. Дерево Git совпадает с исправленным `222693bfaf66e3c8cd844e281360a81ae02c7192`. [GitHub Actions](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46570793348)

Оставлены прежние Xcode 27.1, Bazel 9.2.0, ARM64 release `-c opt`, Build 183 и изоляция `com.jerkgram.ios.next`. Дополнительные probes не запускались. Результат компиляции и артефакт ожидаются.

### Исправление TelegramCore и следующий Performance Gate

Полный лог run `46570793348` подтвердил шесть ошибок Swift в `//submodules/TelegramCore:TelegramCore`. Три относятся к типам значений в цепочке авторизации бота, две к владению объектами в отложенных callbacks, одна к порядку аргументов публичного API Postbox. Сборка остановилась до упаковки. [Лог сборки](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46570793348)

Исправления синхронизированы с `next/reconstruction` в `854308eafedbbcf5cb8a66b671648b0ce791a123`. Авторизация продолжает работу с аккаунтом, который вернул импорт, включая перенос в другой DC, и повторно проверяет текущую сессию перед активацией. Публикация privacy и обновление blocklist происходят после commit. Отложенное обновление в main queue пропускается, если владелец освобождён или его сессия закрыта. Вызов истории бота использует порядок аргументов публичного API без изменения обработки дыр.

Swift 6.2.1 на Linux прошёл 8 адресных сценариев на синтетических заменах зависимостей с `-warnings-as-errors` и синтаксический разбор четырёх изменённых файлов. Проверены YAML и Bash workflow. Для сборки добавлен `--keep_going`. Общий compile cache probes не подключён: он рассчитан на debug simulator, а release BuildConfig встраивает Telegram API hash в скомпилированные результаты.

Запущен один Performance Gate на `next/reconstruction-performance` с SHA `881347154e366e521cc5a404d74eca01f04da3a4`. Run `46589918558`, попытка 1, при регистрации `in_progress`. Сохранены release-конфигурация и изоляция приложения. Следующий шаг — проверить итог компиляции и, при наличии IPA, провести сценарий проверки на iPhone. Phase 5E остаётся приостановленной. [GitHub Actions](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46589918558)

### Остановка холодных повторов после run 46589918558

Полный лог зафиксировал 9010 процессов Bazel за 4294.873 с. TelegramCore прошёл компиляцию. Следующий сбой в `ChatPresentationInterfaceState` вызвали две исторические ссылки на удалённый `jerkgramIsRetainedExcludedChat`. В `f3568dfa3ae9e877b32c8fa9b315efaec60bc153` проверка для отправки сообщений и реакций выполняется через публичные функции разрешений TelegramCore. Сохранённые peer-данные Build 183 с битом 30 остаются read-only после исключения. Для обычных чатов действуют штатные проверки.

Сверены 113 изменённых Swift-путей с pinned Telegram и Build 183. Проверены 687 исторических имён в изменённых исходниках, оставшиеся кандидаты из публичных деклараций, видимость новых API на границах пакетов и прямые импорты в BUILD. Других подтверждённых осиротевших вызовов не найдено. Изменённый код разрешений прошёл 24 проверки в изолированных Swift-модулях с тестовыми peer-типами. Это проверка правила доступа. Полная компиляция iOS и downstream-целей остаётся открытой.

Локальная `next/reconstruction-performance` на `34e1bb751fc8819a68406c13c638bac04024bef5` содержит то же исправление и один оптимизированный ARM64 Bazel-проход с `--keep_going`. Disk cache сохраняется отдельным шагом и при ошибке сборки. Из BuildConfig экспериментального приложения убран API hash на этапе компиляции. Существующий упаковщик добавляет его только в Info.plist финального приложения и шести расширений перед подписью. Кэш содержит только Bazel CAS до упаковки. Профили, legacy signing и Watch исключены из этого прохода. Обычная ветка BuildConfig сохраняет прежний источник значения.

Linux Bazel 9.2.0 подтвердил два попадания в disk cache с новым output root после намеренно упавшей сборки. Проверены YAML/Bash и сценарий упаковки на синтетических бандлах с заменой codesign. Реальные объём кэша, доля попаданий Swift actions, время загрузки и работа IPA с новой конфигурацией требуют подтверждения на macOS и устройстве. Результаты завершившегося run без настроенного кэша восстановить этим маршрутом нельзя.

Ветки остаются локальными. По отдельному разрешению следующий gate запускается один раз с новой конфигурацией. По его логу проверить сохранение или восстановление disk cache, объём и число попаданий, затем валидировать IPA при успешной сборке. Phase 5E приостановлена.

### Performance Gate с проверкой подписанной конфигурации

Локально прослежен путь API hash из `Info.plist` через `BuildConfig` в сеть, вход по телефону, passkey и бот-авторизацию. Runtime этого прохода совпадает с `34e1bb751f`. Упаковщик теперь подписывает расширения и приложение как бандлы после записи plist и двух load commands. Вложенный код подписывается первым. На macOS перед компиляцией проверяется, что переподпись двух compatibility dylib сохраняет их содержимое без подписи. На готовой IPA проверяются подписи извлечённых бандлов, entitlements, Mach-O load commands и одинаковый API hash в приложении и расширениях.

На Linux проверены страницы подписанных assets, добавление load commands в синтетический ARM64 Mach-O и отказ при изменении payload с заменой macOS codesign. Реальная подпись IPA и авторизация на iPhone ещё открыты. В workflow попытка сохранить Bazel disk cache выполняется после ошибки компиляции и до передачи API hash упаковщику. Превышение целевого размера выдаёт предупреждение и не отменяет попытку сохранения.

По отдельному разрешению запущен один Performance Gate `46603476398`, попытка 1, SHA `1a97442be7c5ed353f4cd8bde4bc1afff137fe9a` на `next/reconstruction-performance`. При регистрации `in_progress`. [GitHub Actions](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46603476398)

### Манифест подписанных dylib и сохранение результата компиляции

Run `46603476398` остановился до Bazel. Подпись и её проверка прошли, а сравнение после снятия подписи отклонило `FilePickerFix.dylib`. Убраны снятие подписи и отдельный preflight повторной подписи. Упаковщик проверяет закреплённые SHA-256 исходных dylib, подписывает и проверяет их штатным `codesign`, затем до упаковки сохраняет SHA-256 подписанных файлов во внешний `*.dylibs.json`. Верификация IPA сверяет извлечённые файлы с манифестом текущей попытки и повторно проверяет подписи файлов и бандлов. API hash записывается в Info.plist до подписи. Runtime неизменен.

При успешной компиляции CI загружает отдельный `Jerkgram-Build183-NEXT-COMPILE-OUTPUT-NOT-INSTALLABLE` с неизменённым выходом Bazel и SHA-256 до начала упаковки. Артефакт кандидата загружается после полной проверки. Параметры release, disk cache и `--keep_going` сохранены. Локально проверены путь упаковки, отклонение изменённой dylib и отклонение манифеста другой попытки на ARM64 fixture с заменой macOS codesign.

По отдельному разрешению запущен один Performance Gate `46607033233`, попытка 1, SHA `3df62210d46192d9f9990d0ced199d9f340d30c8` на `next/reconstruction-performance`. При регистрации `in_progress`. [GitHub Actions](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46607033233)

## Engineering remediation

Phase 5A–5D не приняты. Вход — `../FULL_ENGINEERING_REVIEW.md`. [Таблица JG-00–JG-18](docs/jerkgram-next/engineering-remediation.md)

Группы `f9030181e7`, `7652d3f164` и `4f6bb6721e` исправляют тип SettingsUI, CDN OFF, подключение и завершение операций Saved Tags, пересоздание folder badges, повторные загрузки blocklist и ожидание архива перед первым кадром. Архив читает диапазон отдельно от нативной истории.

Дальнейшие группы исправляют Safe Login, read RPC, допуск отправки, порционную обработку перевода, archive JSONL и цитаты, реактивный Glass, sponsored-видимость и reconciliation Bot Inbox. Вместо общего поколения остаются узкие политики тегов, папок и перевода. Полный список коммитов и конкретные границы каждого исправления в таблице.

Выполнены локальные проверки stable IDs, scoped revisions, изменённых архивных и Safe Login сценариев и wiring sponsored. Swift source parser и `git diff --check` прошли. Добавлены XCTest на Postbox-диапазон и account-owned sponsored signal. iOS-компиляция, XCTest, замеры и приёмка на устройстве остаются открытыми. CI, signing workflow, Phase 5E и Settings 2 не менялись.

Открытые риски до приёмки включают media eviction и orphan hardlinks, полностью удалённое окно, нативный импорт Build 183, срок автоотправки при длинном upload и sideload/entitlements. Следующее действие после отдельного разрешения — один release gate с текущим cache, затем проверки на iPhone по таблице.

### Адресное исправление Glass observer

`81580acf83` заменяет блоковые callbacks на selector-based NotificationCenter, с публикацией через main queue и снятием подписки при dispose. Swift 6.2.1 parser прошёл. JG-04 и JG-12 остаются частично открытыми. Сборка `9e8c929f1fb70a4b4b8aab7647dd748ae2f8435b` использует прежний workflow с восстановлением disk cache, `--keep_going` и артефактом компиляции до упаковки. [Run 46646838820](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46646838820)

### Публикация исправлений и предстоящий upstream 13.5

Оба compile blocker исправлены в `00583481dc`. Подготовленный локальный SHA для следующей IPA — `fdf7059ef1e6cdb496fd131a8a824bc116b9a265`. Существующий workflow сохраняет Bazel disk cache, `--keep_going` и артефакт компиляции до упаковки. После восстановления штатного запроса расширенного сетевого доступа коммит опубликован fast-forward. Удалённый HEAD подтверждён: `fdf7059ef1e6cdb496fd131a8a824bc116b9a265`. Push запустил один [run 46847898073](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46847898073), при регистрации `queued`.

Ожидается Jerkgram Stable на Telegram 13.5. Перенос Next на upstream 13.5 запланирован отдельной задачей. Работы по переносу пока не начаты. Главная цель Next — существенное улучшение реальной производительности клиента. После первой рабочей IPA продолжатся независимые архитектурное ревью и оценка производительности.

### TelegramUI compile blockers

[Run 46847898073, attempt 2](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46847898073/attempts/2) дошёл до TelegramUI. Bazel выполнил 9838/9909 действий, включая 7503 попадания в disk cache. Elapsed 3263.155 с.

Коммит `16695128a8a3f24895fc945255e76bdfc0011547` добавляет импорт SwiftSignalKit и типы проекции блокировок, распаковывает optional-теги и выносит обработчики избранных стикеров и фильтра истории из большого инициализатора. В обработчике фильтра найдены ещё два вызова с `MemoryBuffer?` вместо `MemoryBuffer`. Проверка сигнатур и Swift 6.2.1 type-check выделенных фрагментов с операторами SwiftSignalKit и fixtures для iOS API прошли. Полная компиляция iOS ожидает результата CI.

Экспериментальная ветка опубликована с SHA `f08522fae8b8344fb27c80042bf893732b822f51`. Запущен один [Performance Gate 46874742598](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46874742598) с прежним Bazel disk cache и `--keep_going`. JG-04 и JG-12 остаются открытыми.

### Первый device runtime — исправление Postbox после авторизации

Performance Gate [46874742598](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46874742598) собрал исходный IPA `f08522fae8`. На первом iPhone после авторизации произошёл trap на Postbox. По UUID, Swift witnesses и ARM64 коду адрес `0x271e08` подтверждён как `_AdaptedPostboxEncoder.singleValueContainer()`, вызванный сериализацией `[String: Bool]` в `StoredJerkgramPrivacy`.

Исправления находятся в `fc7f6460258516ffcbe9aca76546aae1784a0e94` (reconstruction) и `78992215fa0706ce2c103f3adebeb62090ea0537` (reconstruction-performance). Production-кодек Postbox на Linux воспроизвёл прежние trap privacy, retention, archive, скаляров ItemCache и чтения порядка папок. Round-trip исправленных схем и пять новых XCTest прошли. Открыты XCTest bootstrap в настоящей транзакции на iOS и повторная проверка авторизации на iPhone. Глобальный кодек и IPA pipeline сохранены.

В оригинальном IPA по одной compatibility dylib в Frameworks, с одиночной командой загрузки на файл и теми же arm64 секциями, что у Stable Build 183. Копии в корне видны в установленной версии. [Доказательства, аудит и ограничения](docs/jerkgram-next/device-postbox-crash.md). Ветки синхронизированы локально. Новый CI и публикация ожидают отдельного разрешения.

### Persistence compatibility gate перед повторным IPA

В `daf80f2d146d923b0ffffad54dd1761d788dcba2` добавлен локальный gate на production Postbox encoder/decoder и текущих моделях. Swift 6.2.1 Linux выполнил 11 XCTest. Проверены обе ветки Safe Login, перенос legacy overrides, повторный bootstrap, изоляция при переключении аккаунтов, сохранение байтов между чтениями и повреждённые записи порядка папок. Для папок проверяется структура до декодирования и сохранён предел 256 ID. [Команда, покрытие и ограничения](docs/jerkgram-next/postbox-persistence-gate.md).

Bazel query подтвердил включение обоих production-файлов в TelegramCore и теста вместе с StateSyncFixture в TelegramCoreTestsLib, которую включает iOS test bundle. Host-транзакции держат только сериализованные байты в памяти. Сборка и выполнение транзакционного XCTest с SQLite на iOS и повторная авторизация на iPhone остаются открытыми.

Опубликован `450764f783faa2ab8839ebbdbda6a1dbb91e4c26` на next/reconstruction-performance. Запущен один [Performance Gate 46885396925](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46885396925), при регистрации `in_progress`. Workflow IPA, compatibility dylib, диск-кэш, `--keep_going` и экспериментальная bundle identity сохранены. Повторный запуск требует отдельного решения по результату.

### Device Performance Gate и возобновление Phase 5E

Контрольная точка runtime — `450764f783faa2ab8839ebbdbda6a1dbb91e4c26`, локальный тег `next/phase-5ad-device-baseline`. [Performance Gate 46885396925](https://github.com/ghostbase-sg/jerkgram-telegram-builder/actions/runs/46885396925) завершился успешно. Владелец установил IPA, подтвердил авторизацию и обнаружил временные настройки Next в Data and Storage. Доступные функции предварительно работают по его наблюдениям.

На iPhone 14 Pro в Low Power Mode владелец отметил плавность быстрой прокрутки списка, длинной переписки с медиа, клавиатуры, переходов между чатами и профилями и прокрутки при загрузке медиа. Плавность сохранялась через 15–20 минут. Субъективно близко к Official Telegram. Смена аккаунта, обычный режим, объективные замеры и полная функциональная/визуальная приёмка остаются открытыми.

Предварительный gate разрешает Phase 5E. [Матрица 22 зон](FUNCTIONAL_PARITY_MATRIX.md) сверена до внесения runtime-изменений Phase 5E. Settings 2, Time Machine и перенос upstream 13.5 вне текущего этапа.

### Phase 5E — Settings и сведения профиля

Локальный runtime-коммит `9ec7302d449a2a3d411fa66366926586c32d3e26` переносит временные строки из Data and Storage в секцию Jerkgram основных Settings. Подключены Basic Functions, Ghost Mode, Messages, Appearance, Local Premium и политика хранения в Data and Backup. Использованы нативные ItemList/PeerInfo и исходный каталог Airplane. В профиль возвращены локальные сведения и скрытие собственного номера. Предпочтения мигрируют в account Postbox с отдельным флагом.

Пройдены 12 XCTest на Swift 6.2.1 Linux с production Postbox codec, проверены геометрические точки интеграции по исходникам, Swift parser и адресный type-check контроллера Settings с SwiftSignalKit. Сборка iOS и проверка визуала на устройстве для этого SHA открыты. [Доказательства и self-review](docs/jerkgram-next/phase-5e-settings-profile.md) · [Матрица](FUNCTIONAL_PARITY_MATRIX.md) · [Backlog](BACKLOG.md).

Ближайший связанный срез — S11 own-profile appearance и оставшиеся S09/S10 поверхности. Требуются account-scoped локальная проекция и владение анимациями по видимости, с раздельной проверкой интерфейса и ресурсов. Контрольная IPA остаётся зафиксирована тегом `next/phase-5ad-device-baseline`. Ветка performance, Settings 2 и upstream сохранены.

### Phase 5E — Ревью профиля и локальная внешность

Runtime `52211eac1241ae06c453ef2d061794a4249d1e93`. Замечания E-01–E-07 разобраны адресно. Подписки профиля ограничены появлением, hierarchy и primary account. Settings используют проекцию страницы. Исправлены предупреждение о номере и display/copy ID. Сверены все 44 точки регистрации Build 183. Добавлены статичный материал на нативном cover и локальный редактор цветов собственного профиля с проверкой записи в account Postbox. [Доказательства и сравнение четырёх реализаций](docs/jerkgram-next/phase-5e-appearance.md).

Локально прошли 16/16 XCTest с production Postbox codec, Swift parser для 15 файлов и ограниченный SwiftSignalKit type-check SettingsUI с UIKit fixtures. CI, iOS-компиляция и тесты устройства для нового SHA не выполнялись. Контрольная IPA остаётся `450764f783faa2ab8839ebbdbda6a1dbb91e4c26`.

Далее в S09–S11/S17 проверить видео-выходы в нативном playback, локальный emoji status и expiry, включая владение при показе и уходе. Остаются device gate, Visual Parity, app icons и остальные поверхности в [Backlog](BACKLOG.md) и [матрице](FUNCTIONAL_PARITY_MATRIX.md). Settings 2, upstream 13.5 и Time Machine вне текущего среза.

### Phase 5E — E-08–E-13, локальный статус и lifecycle аватара

Runtime `d994e9061305538620e4e57456753a9551fc23b9` и `aa19e4b3cf02caa4e3aa0ce85514b29010662890`. Аватар доставляет пару из одной эмиссии и отменяет прошлый ресурс. Поздние callbacks видео проверяют идентичность владельца. Локальные цвета патчат только выбранные поля и отключаются с сохранением значений. Локальный emoji status с expiry применяется в своём PeerInfo и корневом заголовке списка чатов. Материал cover в Low Power Mode использует подготовленный кадр 128×128.

Локально прошли 18/18 XCTest с production Postbox codec и отдельный XCTest таймера с production SwiftSignalKit. Swift parser прошёл 21 файл, SettingsUI прошёл host type-check с UIKit fixtures. Новый lifecycle-тест ImageNode включён в DisplayTestsLib и ожидает iOS. Device Baseline `450764f783faa2ab8839ebbdbda6a1dbb91e4c26` сохранена. CI и IPA не запускались.

Открыты непрерывное полотно профиля, дополнительные video outputs, остальные поверхности Glass и потребители локального оформления. Следующий видеосрез должен доказать одну decoder session при одновременном показе через post-decode выдачу кадра. [Ревью E-08–E-13](docs/jerkgram-next/phase-5e-profile-continuity.md) · [Backlog](BACKLOG.md) · [Матрица](FUNCTIONAL_PARITY_MATRIX.md).

### Phase 5E — E-14–E-20, viewport профиля и режимы полей

Runtime `24bc1ad143f892ae9ccef87287eff6d9d1021fed`. Устранены конфликты сигнатуры материала и владения статусом ChatList. Аватарный материал непрерывен за header, секциями и panes. Один подготовленный кадр используется и в обычном режиме, и в LPM. Обработчик отменяет ожидающий запрос закрытого профиля и сохраняет только последний запрос активного владельца. Редактор открывает inherit, override и clear каждого поля, включая отдельную очистку emoji status. S02 указывает Settings → Jerkgram → Ghost Mode.

19/19 XCTest с production Postbox codec, отдельный тест production SwiftSignalKit для статуса, семь проверок геометрии и parser для 34 Swift-файлов накопленной Phase 5E прошли. Сверены объявления и зависимости 11 BUILD-пакетов. iOS type-check, UIKit XCTest, снимки и замеры открыты. Device Baseline `450764f783faa2ab8839ebbdbda6a1dbb91e4c26` сохранена. CI и IPA не запускались.

Открыты дополнительные источники профильного фона, видеобэкдроп и оставшиеся потребители локального оформления. Следующий видеосрез должен решить compressed passthrough в одном decode и подтвердить его на устройстве. [Ревью E-14–E-20](docs/jerkgram-next/phase-5e-viewport-and-editor.md) · [Backlog](BACKLOG.md) · [Матрица](FUNCTIONAL_PARITY_MATRIX.md).

### Phase 5E — E-21–E-25 и Static Appearance Gate

Runtime `df62d64e655b57288f5c2aa2db888e7e7d9328bb`. Legacy clear сохраняет явную маску, пустое подтверждение picker очищает статус, а истёкший локальный выбор отдельно отображается с действующим серверным статусом. Links сохраняет нативную заливку. OFF и Reduce Transparency отключают парную доставку кадров при следующей нативной перепривязке. [Проверки E-21–E-25](docs/jerkgram-next/phase-5e-static-appearance.md).

Production Postbox codec: 20/20 XCTest после воспроизведения E-21 на прежнем коде. SwiftSignalKit: пройден lifecycle-тест таймера. Swift parser: 34 накопленных файла Phase 5E. UIKit XCTest, контраст, снимки, переходы и измерения на устройстве открыты.

Отдельный release-кандидат подготовлен на `next/static-appearance`. Device Baseline `450764f783faa2ab8839ebbdbda6a1dbb91e4c26` и тег `next/phase-5ad-device-baseline` сохраняются. Видеодекодирование приостановлено. Следующий шаг после gate — проверить IPA и static appearance на iPhone, включая OFF, Reduce Transparency, Links, expansion и срок emoji status.
