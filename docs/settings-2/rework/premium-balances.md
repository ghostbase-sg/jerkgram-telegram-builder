# Premium и локальные балансы — изолированная переработка

Результат находится в `artifacts/settings2-rework/premium/after/`. Замороженный `published-build185-source`, соседний upstream, общие патчи и сценарии сборки не изменялись. Контроллер GhostBase принадлежит основному исполнителю; изменения ниже необходимо интегрировать там.

## Реальное переиспользование

| Область | Исходный компонент | Интеграция и адаптация | Остаётся проверить |
|---|---|---|---|
| Полный Premium экран | `PremiumUI/Sources/PremiumIntroScreen.swift`, content background 1840–1894, screen 3468–3874, nav host 4244 | Новый `PremiumUI/Sources/JerkgramLocalPremiumScreen.swift`: штатные ScrollComponent/ExternalState, внешнее размещение звезды в scrollView, 220pt intro geometry, 414pt cap, safe band, исходные title scale/collapse, top EdgeEffect и navigation overlay, snap 0/123, overscroll и 300pt gradient. Это отдельный экран, не вставка звезды в ItemList | Сравнить с референсами на устройстве; светлая/тёмная тема, навигация и интерактивный возврат |
| Сцена/частицы/поворот | `PremiumStarComponent/Sources/PremiumStarComponent.swift`: `loadCompressedScene("star2", version: 7)`, setup/updateColors, исходные жесты и SCNView | Вызывается оригинальный компонент без копирования рендера и без `backgroundColor` override. Оригинальная палитра 6a94ff/9472fd/e26bd3. Когда экран/звезда не видимы, child удаляется, поскольку версия компонента не применяет `isVisible` в update; его deinit освобождает таймер | Измерить GPU/RAM/таймеры при уходе, повторном входе и сворачивании |
| Настройки Premium | `ListSectionComponent`, `ListActionItemComponent.Toggle` | Родные секции и переключатели, multiline title, целая строка кликабельна, disabled дочерние элементы. Группы: оформление / загрузки / остальные возможности. Маркетинг/покупка отсутствуют | Dynamic Type, VoiceOver, длинные названия |
| Представление баланса | `StarsTransactionsScreen/Sources/StarsBalanceComponent.swift` (native `.stars` и `.ton`) | Полная исходная композиция скопирована в `JerkgramLocalBalanceComponent.swift`; внедрены строка суммы и локальный subtitle, удалено чтение глобального defaults из renderer. Сохранены native rounded font, раздельная интегральная/дробная типографика, glyph и button composition. Ширина текста учитывает glyph, высота не ограничена 50pt | Очень большие суммы/узкий экран, переносы, обе темы |
| GRAM в кошельке | `WalletScreen.swift`, `WalletNavigationBalanceComponent` 343–565 | Исследовано штатное атомарное значение и `formatTonAmountText`, glyph `Wallet/TopGram`. Для общего крупного баланса использован **существующий native TON mode StarsBalanceComponent**, который использует цветной `Ads/GramBig` | В выключенном override сохранить штатный баланс/состояние загрузки |
| Иконки главных строк | `PresentationResourcesSettings.swift`: `stars`, `ton`, `premium` | Все три — родные цветные tiles. Raw `Item List/Icons/Gram` является шаблонным символом и не должен выводиться напрямую | Согласованность размера tiles |
| Форматирование | `TelegramStringFormatting/TonFormat.swift` | Локальный форматтер использует точный Decimal и separator из PresentationDateTimeFormat. Это необходимая адаптация: `formatStarsAmountText` ограничивает целую часть Int32, тогда как существующий редактор допускает Int64. Максимум 9 дробных разрядов сохранён | Выполнить Swift/iOS проверки значений и локалей |
| Сохранение | Исходные `JerkgramStarsEditorController.swift`, `JerkgramGramEditorController.swift` | Сохранены validators, presets, debounce, flush и account-scoped commit. Preview-строка удалена, исходный native balance перенесён в header. Subtitle содержит только «Локальный баланс / отключён», без второй суммы. Редактируемое поле остаётся единственным повтором суммы | Перезапуск, переключение аккаунта, импорт настроек |

Новые UI-модели и форматтер ничего не записывают. Premium UI получает состояние/действия от существующего SettingsUI: нет проверки покупки, запросов подписки, spoof entitlement, нового хранилища или новых policy-ключей.

## Интеграция GhostBase

Добавить `import PremiumUI`.

После создания `stateAndDisclosure`, **до** создания обычного ItemList `signal`/контроллера, добавить ветку:

```swift
if page == .localPremium {
    let presentation = context.sharedContext.currentPresentationData.with { $0 }
    let botPreference = UserDefaults.standard.bool(forKey: "jerkgram.BotAccount.\(context.account.peerId.toInt64())")
    let initial = jerkgramLocalPremiumSections(
        context: context, state: stateValue.with { $0 },
        strings: presentation.strings.jerkgram, isBotAccount: botPreference
    )
    let updates = combineLatest(
        context.sharedContext.presentationData,
        jerkgramImportRefreshStateSignal,
        context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: context.account.peerId))
    ) |> map { presentation, state, peer -> [JerkgramLocalPremiumSection] in
        let persistentBot = UserDefaults.standard.bool(forKey: "jerkgram.BotAccount.\(context.account.peerId.toInt64())")
        let isBot: Bool
        if case let .user(user)? = peer { isBot = persistentBot || user.botInfo != nil }
        else { isBot = persistentBot }
        return jerkgramLocalPremiumSections(context: context, state: state, strings: presentation.strings.jerkgram, isBotAccount: isBot)
    }
    weak var screen: ViewController?
    let premium = jerkgramLocalPremiumSettingsController(
        context: context, title: presentation.strings.jerkgram.localPremium,
        initial: initial, updates: updates, onWillAppear: reloadSettings,
        action: { key, value in
            if let value {
                arguments.updateBool(key, value) // existing guards + persistence
            } else if key == "downloadBoost", JerkgramLocalPremiumPolicy.enabled {
                let picker = jerkgramDownloadBoostController(context: context, selected: stateValue.with { $0.downloadBoost }, select: { mode in
                    guard JerkgramLocalPremiumPolicy.enabled else { return }
                    updateState { current in
                        var updated = current
                        updated.downloadBoost = mode
                        return updated
                    }
                })
                screen?.push(picker)
            }
        }
    )
    screen = premium
    return premium
}
```

Mapper использует существующий `GhostBaseSettingsState`: объявление структуры должно быть internal, а не private. Другие private типы/функции GhostBase из адаптеров не вызываются. `onWillAppear: reloadSettings` сохраняет штатную актуализацию состояния при возврате.

`jerkgramImportRefreshStateSignal` уже включает premium policy notification, local appearance updates и импорт настроек. Не заменять его отдельным набором UserDefaults observers.

Удалить прежнюю ветку `JerkgramPremiumSettingsHeaderItem(...)` из `headerItem:`; сохранить about header. Имя этого файла теперь содержит factory и mapper, а прежнего star-only типа больше нет. Не оставлять неиспользуемую старую `.localPremium` ItemList страницу: она должна открывать dedicated экран. Если ветка entries временно сохраняется как недостижимый fallback, исправить её группы/русские подписи тем же способом.

В главных строках заменить summaries:

```swift
JerkgramLocalBalancePresentation.summary(enabled: state.localStarsEnabled, raw: state.localStarsAmount, dateTimeFormat: presentationData.dateTimeFormat, languageCode: strings.languageCode)
JerkgramLocalBalancePresentation.summary(enabled: state.localGramEnabled, raw: state.localGramAmount, dateTimeFormat: presentationData.dateTimeFormat, languageCode: strings.languageCode)
```

`ghostBaseSettingsEntries` потребуется передать `PresentationDateTimeFormat` (например, отдельным параметром; вызов имеет presentationData). Не создавать новый источник состояний ради форматтера.

Заменить имена иконок главных строк на `Jerkgram/NativeStars`, `Jerkgram/NativeGram` и обработать эти sentinel значения в `.valueDisclosure`/`.disclosure` item mapping:

```swift
case "Jerkgram/NativeStars": return PresentationResourcesSettings.stars
case "Jerkgram/NativeGram": return PresentationResourcesSettings.ton
case "Jerkgram/NativePremium": return PresentationResourcesSettings.premium
```

Для editor header используются **другие**, исходные крупные currency glyphs: `Premium/Stars/BalanceStar` и `Ads/GramBig`.

## Source inclusion

PremiumUI уже имеет зависимости ListSectionComponent, ListActionItemComponent, ScrollComponent, EdgeEffect, PremiumStarComponent, ViewControllerComponent и MultilineTextComponent; его glob `Sources/**/*.swift` включает новый файл. SettingsUI должен включить новые after-файлы и зависимости исходного StarsBalanceComponent: ComponentFlow, ButtonComponent, BundleIconComponent, MultilineTextComponent, PresentationDataUtils, TelegramStringFormatting (проверить текущий итоговый BUILD при интеграции; этот исполнитель его не менял).

Редакторы взяты из соседнего source tree: frozen published snapshot содержит 46 изменённых файлов и не включает Stars/GRAM editor files. Сохранённые блоки persistence/validation сопоставлены с этими исходниками; это не означает, что соседний source tree тождественен замороженному build185 во всех остальных файлах.

## Проверка

Проведено статическое сравнение исходных блоков header geometry/navigation с PremiumIntro, resource paths с каталогом и неизменности persistence/validation/autosave в двух редакторах. Локальный Swift/iOS toolchain отсутствует; сборка по условию задачи не запускалась. Нет заявлений об успешной компиляции или визуальной приёмке. Нужны проверки на iPhone: темы, Dynamic Type, длинные суммы, русская/английская локаль, жест возврата, appearance/account updates, поведение переключателей после выключения master и производительность сцены.
