# О Jerkgram и поддержка — изолированная переработка Build 185

Статус: исходники подготовлены для интеграции, без сборки и визуальной приёмки. Замороженные `published-build185-source` и соседний upstream не изменены. Изменения находятся только в `artifacts/settings2-rework/about/after/`.

## Точные действия интеграции (владелец GhostBaseSettingsController)

1. Перенести два Swift-файла и каталог `AboutPlane.imageset` из `after/` в соответствующие пути исходного дерева. Новых Swift-компонентов вне этих файлов нет.
2. `JerkgramAboutSettingsHeaderItem` теперь **ListViewItem + ItemListItem**, а не `ItemListControllerHeaderItem`. Конструктор: `JerkgramAboutSettingsHeaderItem(theme: presentationData.theme, strings: presentationData.strings, sectionId: section)`. Добавить отдельный case `aboutIdentity` в `GhostBaseEntry`, обработать `section`, `stableId`, `==`, `item(...)`. В `.about` вставить этот case первым, до ссылок, в отдельную секцию; ID должен быть уникальным. Нельзя передавать этот объект через `ItemListNodeState.headerItem`.
3. Убрать ветку `(page == .about ? JerkgramAboutSettingsHeaderItem(...) : nil)` из `headerItem` возле прежней строки 4251; Premium оставить без изменений. Оставить штатный navigation title «О Jerkgram» и обычное поведение `ItemListController`.
4. Сохранить существующие ссылки JerkgramApp, JerkgramCommunity, GitHub и `settings2Support`, текущий telemetry toggle и его ключ. Вызов `jerkgramDonationController(context:)` не изменился.
5. В `SettingsUI/BUILD` добавить недостающие прямые зависимости: `//submodules/Components/SheetComponent`, `//submodules/SegmentedControlNode`, `//submodules/TelegramUI/Components/GlassBarButtonComponent`. В frozen BUILD уже есть ComponentFlow, ViewControllerComponent, MultilineTextComponent, BundleIconComponent, ButtonComponent, QrCode, Display, AsyncDisplayKit, SwiftSignalKit. Не добавлять зависимость SettingsUI → TelegramUI (полный модуль): это цикл. Assets уже входят через TelegramUIAssets `glob(["Images.xcassets/**"])`.
6. Переименовать локализованное `anonymousAnalytics` в UI: RU «Статистика использования», EN «Usage Statistics» (имя свойства можно сохранить). Frozen `anonymousAnalyticsDescription` уже честно раскрывает случайный псевдонимный ID установки, связность между днями, открытия/сессии, модель/регион, версии iOS/Jerkgram, отсутствие Telegram ID/сообщений/контактов и прекращение сбора/отправки с очисткой очереди при OFF. Сохранить весь этот текст. `JerkgramAnalyticsV3.swift` и `JerkgramAnalyticsV3Bridge.swift` подтверждают эти поля и install/session events; менять механизм сбора не требуется.
7. Не добавлять лицензии или пункт отладки. Существующий недоступный из about `.debugResearch` и его обработчик сохранить для будущего возврата.

## Доказательство переиспользования

Все исходные пути ниже относительно соседнего `analytics-v3-source-13.2`.

| Экран/часть | Оригинальный владелец | Переиспользование и точка интеграции | Адаптация и причина |
|---|---|---|---|
| О приложении: прокрутка | `submodules/SettingsUI/Sources/Privacy and Security/GlobalAutoremoveHeaderItem.swift`, `Recent Sessions/RecentSessionsHeaderItem.swift` | `ListViewItem` configure/update lifecycle, `ListViewItemNode`, `itemListNeighborsGroupedInsets`, async `TextNode`; `JerkgramAboutSettingsHeaderItem` становится реальной первой строкой списка | Вместо animationNode — фирменный ASImageNode; вместо инструкции Telegram — версия Jerkgram, build, Telegram base. Никакого sibling header над list/navigation, ручного contentOffset или отдельной навигационной анимации. Прокруткой/клиппингом владеет ListView. |
| О приложении: компоновка | `RecentSessionsHeaderItemNode.asyncLayout()` | Оригинальные illustration bounds 128×128, y −10, начало текста 124+8=132, safe list insets и центрирование | Дополнительная измеряемая строка названия и многострочные сведения версии. UIFontMetrics; высота текста не ограничена, шрифт не уменьшается ради вмещения. 8pt между текстами и 16pt снизу — адаптация двух текстовых блоков вместо нативного единственного. |
| Самолётик | `Telegram/Telegram-iOS/JerkgramGlassSolid.icon/Assets/Plane.svg` | **Байт-в-байт** скопирован в `submodules/TelegramUI/Images.xcassets/Jerkgram/Settings/AboutPlane.imageset/Plane.svg`; UIImage(bundleImageName:) | Только template tint текущим accent color для читаемости тем. SVG path, viewBox, прозрачный фон сохранены. Нет Oval.svg, иконки приложения, backplate, скругления, генерации или перерисовки. Поля внутри исходного 1024×1024 SVG сохранены; в native 128pt контейнере видимая геометрия самолётика меньше контейнера. |
| Поддержка: sheet | `submodules/TelegramUI/Components/Stories/StoryQualityUpgradeSheetScreen/Sources/StoryQualityUpgradeSheetScreen.swift` (изучен полностью), `submodules/Components/SheetComponent/Sources/SheetComponent.swift` | Целиком перенесён механизм host `ViewControllerComponentContainer`, `SheetComponentEnvironment`, `SheetComponent`, ActionSlot анимации закрытия; `JerkgramDonationSheetComponent` | Upgrade content заменён платёжным содержимым, удалён callback покупки, тема `.default` вместо forced `.dark`. Сохранены native scroll view, floating panels/regular metrics, safe insets, dim tap, свайп закрытия/animateOut, flatModal, status bar Ignore. Никакого ActionSheetController. |
| Валюта | `submodules/SegmentedControlNode/Sources/SegmentedControlNode.swift` | Реальный `SegmentedControlNode`, `SegmentedControlTheme(theme:)`, selectedIndexChanged | Два пункта GRAM/USDT; `.sizeToFit` 32pt. Текущий выбор определяет и QR, и URL. Native title-only segment не имеет icon API: оригинальные ресурсы показаны отдельным BundleIconComponent непосредственно под сегментом. |
| Ресурсы валют | `submodules/TelegramUI/Images.xcassets/Wallet/TransactionGram.imageset`, `TransactionUsdt.imageset` | Реальный `BundleIconComponent` с существующими именами `Wallet/TransactionGram`, `Wallet/TransactionUsdt` | Только accent tint; системных emoji или рисованных символов нет. |
| QR | `submodules/QrCode/Sources/QrCode.swift`; native использование `ChatQrCodeScreen.swift` и `WalletReceiveScreen.swift` | Реальные `qrCode` signal и `TransformImageNode`, `TransformImageArguments`, ECL Q | URI выбранной валюты вместо contact URL; `.none` вместо logo cutout, белая quiet zone 16pt, чёрные модули для считывания. Из `WalletReceiveSheetContent` взят width policy `min(256, availableWidth − 104)`; height-limit от крупной flip-card не нужен компактному прокручиваемому donation content. Нативный WalletReceiveScreen целиком не подходит: принимает собственный адрес/WalletContext, содержит flip-card, share/own-wallet flow, принудительно формирует native URI без USDT jetton. |
| Primary/copy | `StoryQualityUpgradeSheetContentComponent`, `submodules/TelegramUI/Components/ButtonComponent/Sources/ButtonComponent.swift` | Настоящие `ButtonComponent`, Background.style.glass, 52pt, native `concentricInsets(... sideInset:30)` | Действия wallet open и copy вместо upgrade. Заголовок кнопки меняется на подтверждение копирования. |
| Закрытие | `StoryQualityUpgradeSheetContentComponent` / `GlassBarButtonComponent` | Тот же GlassBarButtonComponent + Navigation/Close + sheetAnimateOut | Локализованная accessibility label. |

## Проверенные платёжные данные и официальные источники

Проверено 28 ноября 2026, первичные источники:

- [TON](https://ton.org/): раздел GRAM прямо определяет Gram как native coin TON и указывает прежнее имя Toncoin. [Официальные media assets](https://ton.org/media/) подтверждают имя/тикер GRAM. Это **не jetton с совпадающим именем**; отдельный GRAM master не добавлен.
- [TON deep links](https://docs.ton.org/onboarding/wallet-apps/deep-links): native transfer — `ton://transfer/<ADDRESS>`; jetton transfer — тот же URI с `jetton=<JETTON_MASTER_ADDRESS>`. Amount опционален.
- [Tether issuer protocols](https://tether.to/en/supported-protocols/), Ton Jetton: USDT master `EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs`.

Получатель для обеих валют: `UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo` (дан владельцем).

Payload GRAM:
`ton://transfer/UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo`

Payload USDT:
`ton://transfer/UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo?jetton=EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs`

Один и тот же вычисленный `transferURL.absoluteString` идёт в QR и кнопку открытия. Amount, text, expiry, payload/BOC отсутствуют. Приложение не подключает кошелёк, не подписывает и не отправляет транзакции. `UIApplication.open` выбирает зарегистрированный обработчик `ton` без привязки к бренду; completion=false показывает локализованное объяснение с копированием/QR. Предварительный canOpenURL/LSApplicationQueriesSchemes не требуется. Кошелёк должен поддерживать jetton query, иначе адрес/QR остаются доступными; фактическую обработку проверять на устройстве.

## Оригиналы и границы проверки

Оба запрошенных `/tmp/codex-clipboard-*.png` отсутствуют в текущей файловой системе. Approved HTML из `reference.json` изучен: donation renderer содержит «Реквизиты не предоставлены», QR placeholder, старую сеть TRON для USDT; собственных оригинальных QR изображений там нет. Встроенные logo/duck/premium/clear media не являются платёжными QR. Старый placeholder не используется как платёжное доказательство и уступает последнему утверждённому требованию TON для обеих валют.

**Не подтверждено:** фактическое содержимое отсутствующих QR владельца, владение/активность адреса, чтение QR из реально отрисованного native UI, поведение установленных кошельков, отображение SVG после actool, светлая/тёмная тема, Dynamic Type и iPhone/iPad в симуляторе. Контракт USDT и native тип GRAM подтверждены официально; неопределённых token master в коде нет. Внешние переводы не выполнялись.

Сравнение с оригиналом на уровне источников: native sheet host wiring, механика dismiss и segmented/button/QR renderer реальные; About использует штатную строку scroll view, а не наслоение поверх title. Визуальное совпадение со скриншотами не заявлено: отсутствуют изображения и Mac/iOS runtime. До приёмки требуется показать обе валюты, переключение туда/обратно без старого QR, copy полного адреса, wallet open success/failure, свайп/close/dim, scrolling/rotation/text size, темы, повторное открытие. Декодировать именно отрисованный QR и сравнить URI с двумя payload выше и с возвращёнными оригиналами владельца.
