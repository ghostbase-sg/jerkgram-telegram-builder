# Phase 5E — Viewport профиля, режимы оформления и проверка связей

База ревью `8adcabe61c9c200195e213ac89f06dee740d27e5`. Runtime `24bc1ad143f892ae9ccef87287eff6d9d1021fed`. Device Baseline — `450764f783faa2ab8839ebbdbda6a1dbb91e4c26`.

| Пункт | Результат | Остаток |
| --- | --- | --- |
| E-14 | `PeerInfoScreen.updatePresentationData` вызывает единый reconcile. Один call site передаёт `dark` владельцу фоновой текстуры. Прежняя ветка `updateAppearance(dark:mode:)` удалена вместе с разделением двух renderer. | iOS type-check. |
| E-15 | `ChatListControllerImpl` владеет видимостью и передаёт только Signal при создании `primaryContext`. Inline context использует значение false по умолчанию. `ChatListLocationContext` хранит сырой серверный статус из своей подписки на main. Штатный picker читает его из primary context. В обратной ссылке parent слабый, подписка статуса не захватывает контроллер. | Нативная компиляция, root/inline, смена аккаунта и проверка серверного picker. |
| E-16 | У аватарного фона один владелец, закреплённый за viewport `PeerInfoScreenNode`. Header раскрывает root через свой нативный cover, секции сохраняют геометрию и разделители с tint, panes получают локальные фоновые цвета. Для chat expansion та же текстура переносится в штатный `expansionBackgroundView` и возвращается обратно. | Кадры и контраст всех pane. Цветные, подарочные и обойные cover остаются на нативном маршруте. Непрерывность этих источников и видеобэкдроп открыты. |
| E-17 | На каждой из пяти строк редактора виден текущий режим. Из строки доступны выбор локального значения, наследование Telegram и явная очистка. Цвет выбирается штатной палитрой, emoji — штатным picker с локальным draft. Явно очищенный статус отличается в Postbox от наследования и сохраняет последний файл. | iOS UI, VoiceOver и сравнение с Build 183. |
| E-18 | Общие Profile/Invite/Calls/Intents consumers сверены по типу сигнала и способу загрузки. Генерации и strict decoded-photo относятся только к немаскированному фото профиля. Direct cache V2, readiness, логика отсутствующего UIImage, анимация установки, unrounded для переходов и исходная генерация placeholder остаются в штатных маршрутах. Разбор изображения через ImageIO переиспользуется между двумя представлениями. | Два `ImageNodeFrameTests` входят в iOS target. Cинхронный кеш, unreadable data, cache miss, readiness, заливка initials и переходы Calls/Invite — в device gate. |
| E-19 | `ProfileBackdropGeometry` строит aspect-fill под текущий viewport. UIImage рисуется с учётом ориентации. Смена ресурса снимает устаревшую текстуру. Theme/rotation меняют поколение, тот же ресурс может сохранить последний кадр до принятия нового. Один worker и максимум одна ожидающая работа на видимый профиль, off удаляет ожидающую. | Instruments и снимки не выполнены. Подтвердить ориентацию пикселей, палитру и энергопотребление на устройстве. |
| E-20 | S02 в матрице указывает Settings → Jerkgram → Ghost Mode. | Просмотр UI на устройстве. |

## Владение материалом и оценка стоимости

`JerkgramProfileBackdrop` удерживает максимум один отображаемый кадр для профиля. Размер основного UIImage ограничен 192×192, около 144 KiB для одного RGBA-буфера до выравнивания. Scratch `telegramFastBlurMore` отдельно достигает порядка 1.13 MiB при 192×192 и stride 768. Площадь viewport, число GPU-композиций и фактическую стоимость текстуры ещё требуется измерить. Обычный режим и Low Power Mode используют один и тот же подготовленный материал. При Reduce Transparency действует нативная непрозрачная поверхность. View, источники и очередь обработки подчинены видимости профиля. Apple разрешает использовать неизменяемый UIImage из фонового потока. [UIImage](https://developer.apple.com/documentation/UIKit/UIImage)

`PeerInfoPaneContainerNode` кеширует локальную PresentationData по идентичности входного объекта. При скрытии фото возвращаются нативные заливки. Scroll использует текущие viewport-данные. Обработка пикселей запускается на смене источника, размера текстуры или темы. `PeerInfoCoverComponent` при пустом subject отдаёт прозрачные цвета, поэтому отдельный blur-слой в его 2000-point контейнере больше не нужен.

## Точки выдачи кадров

`UniversalVideoNode` сохраняет нативное владение в compact, expanded и gallery. Менеджер отдаёт один content node приоритетному текущему владельцу. Параллельное подключение повторно через этот менеджер могло бы вытеснить аватар.

| Штатная ветка | Точка и контракт для будущего output |
| --- | --- |
| Legacy `MediaPlayer` | `FFMpegMediaVideoFrameDecoder` создаёт CMSampleBuffer с CVPixelBuffer. В обоих циклах `MediaPlayerNode`, перед enqueue, можно принять только буфер с `CMSampleBufferGetImageBuffer` и без `DoNotDisplay`. |
| Chunked `MediaPlayerV2`, FFmpeg decoded | `MediaDataReader.readSampleBuffer` V1/V2, после коррекции PTS/seek в `ChunkMediaPlayerV2`, перед `bufferTarget.enqueue`. Проверять CVPixelBuffer и display eligibility, поскольку тот же вызов зависит от режима reader. |
| Chunked, AVAssetReader | `AVAssetVideoDataReader` создаёт `AVAssetReaderTrackOutput` с YCbCr pixel format. Использовать ту же точку после нормализации PTS в `ChunkMediaPlayerV2`. |
| Legacy/Chunked, passthrough | `FFMpegMediaPassthroughVideoFrameDecoder` выдаёт compressed data block. Декодер скрыт в штатном AVSampleBufferDisplayLayer/AVSampleBufferVideoRenderer. `displayedPixelBuffer()` доступен с iOS 17.4, но SDK ограничивает чтение остановленным воспроизведением. Живой выход требует одного явного decode до первичного enqueue с передачей того же готового кадра обоим потребителям. [AVSampleBufferVideoRenderer](https://developer.apple.com/documentation/avfoundation/avsamplebuffervideorenderer/displayedpixelbuffer()) · [Объявление заголовка SDK](https://github.com/dotnet/macios/wiki/AVFoundation-iOS-xcode27.0-b2) |
| Нативный markup аватара | `PeerInfoAvatarTransformContainerNode` передаёт emoji markup в `AvatarVideoNode`. Это отдельный анимационный путь, он не отдаёт CMSampleBuffer через UniversalVideo. |

Видеовыход пока не подключён. Следующий срез должен доказать сохранение аппаратного декодирования на passthrough и один decoder по traces. Контракт вторичного output — слабый attachment к текущему первичному владельцу, максимум один последний декодированный кадр, drop при отставании, seek generation, защита захвата и независимый detach. Playback остаётся у нативного узла. Build 183 `registerSecondaryVideoLayer` не доказывает один decoder при пересылке compressed samples.

## Compile-oriented проверка

Просмотрен накопленный Phase 5E от Device Baseline. Инвентарь — 34 Swift-файла в 11 BUILD-пакетах. Сверены зависимости AccountContext, AvatarNode, ChatListUI, Display/DisplayTestsLib, SettingsUI, TelegramCore/TelegramCoreTestsLib, TelegramPresentationData, EmojiStatusSelectionComponent, EntityKeyboard, PeerInfoScreen и PeerNameColorScreen. Проверены labels/optional types владельцев status, три состояния override, нативные picker mode, projected server status, view lifecycle и потребители ImageNode/PeerAvatar. По исходникам различены два пути во время кеша и инициалов. Нативный SDK локально отсутствует.

- 19/19 XCTest production Postbox codec на Linux Swift 6.2.1, включая все пять полей и legacy schema.
- Тест истечения срока и отмены таймера с production SwiftSignalKit прошёл на Linux.
- Семь исполняемых проверок production-геометрии текстуры и Swift parser `-warnings-as-errors` для всех 34 Swift-файлов прошли.
- UIKit lifecycle tests подготовлены в `DisplayTestsLib`. iOS-компиляция, XCTest с UIKit, Visual Parity и Device Gate открыты.
