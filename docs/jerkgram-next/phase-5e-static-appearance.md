# Phase 5E — Static Appearance Gate

Runtime `df62d64e655b57288f5c2aa2db888e7e7d9328bb`. Device Baseline `450764f783faa2ab8839ebbdbda6a1dbb91e4c26`, тег `next/phase-5ad-device-baseline`. Кандидат публикуется отдельно на `next/static-appearance`.

| Пункт | Результат | Остаток |
| --- | --- | --- |
| E-21 | `updating` сравнивает целевую маску с той, которую восстановит уже изменённая запись. Регрессия изготовляет Build 183 wire с nameColor и без маски. Последовательность override → clear → inherit → override → clear проверена после каждой записи и чтения production-кодеком. Другие поля сохраняются. | Нативная миграция на устройстве. |
| E-22 | `EmojiStatusSelectionComponent.applyItem` передаёт nil только через подтверждённое действие с отсутствующим файлом. Отмена timed preview идёт по ветке закрытия preview без callback. Local editor трактует callback с nil как clear. Preview, draft и сохраняемая проекция согласованы, inherit остаётся отдельной командой. | Действия штатного picker на iOS. |
| E-23 | `ContentsData.effectiveEmojiProjection` получает действующее значение из того же истекающего сигнала, который питает preview. Истёкший локальный выбор хранится и помечается «Срок истёк · Telegram». Срок черновика тоже обновляет preview. Смена/закрытие владельца снимает его подписку. | Два аккаунта, expiry до сохранения, переключение аккаунта и повторное открытие. |
| E-24 | `PeerInfoPaneWrapper.presentationDataForProfileMaterial` оставляет Links на штатной палитре с непрозрачной заливкой во время горизонтального перехода. Остальные panes используют локально подготовленные заливки. OFF и Reduce Transparency освобождают viewport и возвращают штатные цвета. Во время chat expansion картинка переносится в штатный `expansionBackgroundView` и возвращается при завершении. | Фактический contrast и читаемость ссылок, все frames перехода, Reduce Transparency и раскраска panes требуют iPhone. |
| E-25 | Только активный consumer включает парный режим `AvatarNode.bindAvatarImage`. OFF, отсутствующее фото и Reduce Transparency используют нативную доставку без фоновой обработки Jerkgram. При смене режима выполняется одна перепривязка из нативного cache/fetch pipeline. Оба существующих `ImageNodeFrameTests` сохранены. | iOS XCTest и фактические расходы при OFF и включении. |

## Проверки и выпуск

Production Postbox gate на Swift 6.2.1 Linux воспроизвёл прежний сбой E-21 и после исправления дал 20/20. Отдельный тест истечения срока и отмены таймера с production SwiftSignalKit прошёл. Swift parser прошёл для 34 накопленных файлов Phase 5E. История и код до Phase 5E сопоставлены с Device Baseline. У Runtime до Phase 5E одинаковые tracked объекты за пределами конфигурации сборки, icon, локализации bundle и проектной документации.

Кандидат наследует текущую reconstruction. В отдельном worktree восстановлены точные релизные файлы Device Baseline, включая signing, compatibility dylib, упаковщик и экспериментальную bundle identity. Workflow сохраняет Xcode 27.1, pinned Bazel, release flags, `--keep_going`, Bazel disk cache и отдельный compile artifact до упаковки. В ветке изменены только имя запуска, push guard и ярлыки артефактов. При установке кандидат использует идентичность предыдущего экспериментального приложения. Данные Stable изолированы. GitHub ограничивает кеш веткой и default branch, поэтому новая ветка может начать с холодного кеша. Существующий cache pipeline сохранён. [GitHub Actions cache scope](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching#restrictions-for-accessing-a-cache)

Компиляция, подпись, device state, Visual Parity и загрузка IPA отслеживаются отдельно. Видеодекодирование и видеобэкдроп приостановлены.
