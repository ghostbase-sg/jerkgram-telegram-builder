# Независимая проверка About и donation

Проверены два Swift-файла в `artifacts/settings2-rework/about/after/submodules/SettingsUI/Sources/Jerkgram/` против фактических API соседнего source tree версии 13.2 и экспортируемых frozen PresentationStrings/ReleaseIdentity. Sibling-файлы не изменялись. Это проверка источников, не результат Swift-компиляции или runtime-теста.

## Требующие исправления замечания

### P2: сильный цикл удержания donation sheet

`JerkgramDonationController.swift:240–246`: closure `dismiss` захватывает `self` (`JerkgramDonationSheetComponent.View`) сильно. Сам View владеет `sheet: ComponentView`; `ComponentView.currentComponent` удерживает `SheetComponent.content`, а content — `dismiss`. Кроме того, native SheetComponent.View сохраняет свой компонент. Поэтому закрытие окна не освобождает host/content/AccountContext через этот цикл.

Исправить capture на weak:

```swift
dismiss: { [weak self] in
    guard let self else { return }
    self.sheetAnimateOut.invoke(Action { [weak self] _ in
        self?.environment?.controller()?.dismiss(completion: nil)
    })
}
```

`SheetComponentEnvironment.dismiss` выше уже использует `[weak self]`; менять native сигнатуры не требуется. Ссылка: `ComponentFlow/Source/Host/ComponentHostView.swift:138–145, 209`, `SheetComponent.swift:185,423`.

### P2: при переключении валюты остаётся QR предыдущей валюты

`JerkgramDonationController.swift:130–134`: смена payload вызывает `TransformImageNode.setSignal` на прежнем node. В этой версии API default `attemptSynchronously` равен false, преобразование выполняется на concurrent queue и затем применяется через display link. `setSignal` сам не очищает `contents`. Поэтому новое название/выбор и кнопка уже соответствуют USDT, а в QR ещё некоторое время может быть GRAM URI; при ошибке нового рендера прежний код остаётся дольше.

Для обычного случая `qr.reset()` перед setSignal очищает image/contents и отменяет signal. Для строгой корректности при быстрых переключениях **заменять native TransformImageNode на новый при изменении payload**, удаляя старый view из qrPlate. Причина: уже поставленный в display-link очередь apply block не отзывается reset; он должен примениться к отсоединённому старому node, а не вновь показать устаревшую валюту.

Минимальная схема:

```swift
private var qr = TransformImageNode()
// Inside renderedPayload != payload:
self.qr.view.removeFromSuperview()
self.qr = TransformImageNode()
self.qr.isUserInteractionEnabled = false
self.qrPlate.addSubview(self.qr.view)
self.qr.setSignal(qrCode(string: payload, color: .black,
    backgroundColor: .white, icon: .none, ecl: "Q") |> map { $0.1 })
```

Далее существующий asyncLayout/frame применяется уже к новому node. Ссылка: `Display/Source/TransformImageNode.swift:64–81, 95–148`.

## Проверка API и доступности

| Использованный API | Фактическое объявление/результат |
|---|---|
| About ListViewItem configure/update, ItemListItem.sectionId, ItemListNeighbors | Сигнатуры совпадают с `Privacy and Security/Recent Sessions/RecentSessionsHeaderItem.swift:39–73` и `GlobalAutoremoveHeaderItem.swift`. Вызов itemListNeighbors с `topFacet`/`bottomFacet` соответствует фактическому `ItemListNeighborFacet.swift:75`. |
| ListViewItemApply closure, TextNode.asyncLayout, animateInsertion/Removed | Соответствуют существующим native header rows. Новой обязательной функции протокола не обнаружено. |
| JerkgramReleaseIdentity, localized labels | Frozen `TelegramPresentationData/Sources/JerkgramStrings.swift:994` объявляет public enum и public static properties. Это не private символ GhostBase. |
| GlassBarButtonComponent | Имена и порядок size/backgroundColor/isDark/state/component/action соответствуют public init, `GlassBarButtonComponent.swift:28`. `.glass` существует. |
| SegmentedControlNode/Theme | Public theme init(theme:), public node init(theme:items:selectedIndex:), updateTheme, updateLayout(.sizeToFit...) присутствуют в `SegmentedControlNode.swift:49,178,320,342`. |
| SheetComponentEnvironment / SheetComponent | Имена и порядок аргументов совпадают с `SheetComponent.swift:18,92`. `ActionSlot<Action<Void>>` совместим с `ActionSlot<Action<()>>`: Void — Swift typealias (). |
| ViewControllerComponentContainer | Использованный init(context:component:navigationBarAppearance:theme:) существует, `ViewControllerComponent.swift:357`; optional параметры между labels имеют defaults. |
| qrCode / TransformImageArguments / TransformImageNode.asyncLayout | `QrCode.swift:55` возвращает Signal<(Int, transform), NoError>; map {$0.1} имеет правильный тип. `.none` QrCodeIcon существует. Вызов asyncLayout(arguments)() соответствует API, `TransformImageNode.swift:153`. |
| ButtonComponent.Background / ButtonComponent | `.glass`, color/foreground/pressedColor и action доступны; остальные аргументы имеют defaults, `ButtonComponent.swift:349–438`. |
| Ресурсы | `Wallet/TransactionGram`, `Wallet/TransactionUsdt`, `Navigation/Close` существуют. AboutPlane SVG asset находится в sibling after; его фактическую обработку actool проверить на Mac. |

Новых compile blockers в этих вызовах не найдено **при условии интеграции** трёх прямых SettingsUI deps: SheetComponent, SegmentedControlNode и GlassBarButtonComponent. Они отсутствуют в соседнем исходном SettingsUI/BUILD и уже перечислены владельцем About в `about-donation.md`. Прямую зависимость на весь TelegramUI добавлять не нужно.

About header стал ListViewItem: root обязан интегрировать его через entry.item(...), передав sectionId; старый вызов в ItemListNodeState.headerItem не соответствует новому типу/конструктору. Это известное требование интеграции, а не новая ошибка sibling.

## Границы проверки

Тип native GRAM, issuer master USDT и URI-схема здесь повторно не определялись: задача касалась Swift API/захватов/жизненного цикла, а первичные источники уже проверены владельцем платежного адаптера. Новые token master не предлагались. Отправка денег и внешние вызовы не выполнялись.

Нужна runtime-проверка освобождения sheet после повторных открытий, быстрого GRAM→USDT→GRAM без старого QR, чтения итогового QR, обеих тем, размеров текста и возврата из кошелька. Успешная сборка/визуальная приёмка не заявлены.
