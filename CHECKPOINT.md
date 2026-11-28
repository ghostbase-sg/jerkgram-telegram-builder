# Jerkgram Next — Reconstruction checkpoint

Рабочий каталог `/home/pixi/Projects/Jerkgram/iOS/_chatgpt-work/iOS DEV/jerkgram-next/reconstruction`, ветка `next/reconstruction`. База — Official Telegram 13.2 `24638bc69bd083981b178dd1e7f921eebbf7fc46`. Foundation `4d214e60f35b639264acbb43b8f9f98dbbbbbe39` и Redesign `fbc509897c76600da3ee68cc79593e7f6c5025be` сохранены. Незавершённые изменения 4A остались в отдельном checkout `../foundation`. Build 185 остаётся непроверенным кандидатом и не импортирован.

- Подход A и критерии ревью зафиксированы в [стратегии](RECONSTRUCTION_STRATEGY.md), [Architecture V2](ARCHITECTURE_V2.md) и [плане 22 зон](IMPLEMENTATION_PLAN.md).
- Первый срез S01/S16, коммит `8ac563e7040ae105215348fbe237d8497590b5fd`. Native Settings → Postbox авторизованного аккаунта → AdMessages и AdPeers. Платные размещения скрываются по настройке, рекомендации сохраняются. Применение происходит при следующем запросе или построении проекции. Уже открытый экран может потребовать обновления. Автоматический импорт legacy flags и связь с прежним Local Premium master отложены.
- Проверено на Arch ровно 11 Python-тестов: 4 статических проверки wiring и 7 тестов хранения (25 сценариев). Хранилище не выбрано, модели не заменяют настоящий Postbox. [Storage fixtures](docs/jerkgram-next/storage-protocol.md)
- Workflow probes `34e3aee6a409f5c06108b1c5f7b94cf664c6f6b9`. Локальный Bazel query подтвердил три метки и включение Swift XCTest. Разобраны YAML и Bash. Swift XCTest, Xcode-компиляция, устройство и измерения пока не выполнены. CI и push не запускались. [Probes](docs/jerkgram-next/reconstruction-probes.md)

При следующем разрешённом запуске закрыть приёмку текущего среза: compile probes, XCTest, два аккаунта с разными значениями, отсутствие paid entries при сохранении рекомендаций, штатное поведение после выключения и поведение уже открытого экрана. Изменения следующих подсистем не начинались.
