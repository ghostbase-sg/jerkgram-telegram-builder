# Bazel-проверки реконструкции

[Workflow](../../.github/workflows/jerkgram-next-reconstruction-probes.yml) предназначен для отдельной ветки `next/reconstruction-probes` с явным маркером `[run-next-probes]`. Он сохраняет gitlinks upstream и использует абсолютный URL tgcalls при checkout в другом репозитории. Xcode 27.1, ARM64 macOS 27 и SHA-256 Bazel 9.2.0 проверяются до compile probe.

Файл использует локальную синтетическую Bzlmod-конфигурацию без signing и доступа к secrets. Цели — `//submodules/TelegramCore:TelegramCore`, `//submodules/SettingsUI:SettingsUI` и `//submodules/TelegramCore:TelegramCoreTests`. Проверяется включение `JerkgramSponsoredContentTests.swift` в `TelegramCoreTestsLib`. В чистой базе нет отдельного `JerkgramCore` target. Шаги не собирают IPA.

На Arch Linux Bazel 9.2.0 отработал в режиме query с локальными dependency overrides из Foundation, синтетической конфигурацией и выключенной записью lockfile. Он вернул все три метки и точный путь нового теста в `srcs`. YAML и Bash разобраны локально. Настроенный граф macOS, компиляция и доступность simulator runtime 26.5 / iPhone 17 ожидают первого разрешённого прогона.

Дисковый и удалённый action cache выключены. Внутри одной job query, compile и test используют общий локальный выходной каталог. При отдельном пилоте использовать только проверенный synthetic action graph с собственным namespace, доверенным writer и read-only clients. Измерять cache hits, размер и время передачи и обычный wall time. Объявленные входы и транзитивные outputs с signing, generated credentials, реальные конфигурации, IPA и полный Bazel output root остаются вне общего кэша. [Bazel Remote Caching](https://bazel.build/versions/9.2.0/remote/caching)
