# Build187 — общая полупрозрачность вложенных настроек

Изолированные исходники: `artifacts/settings2-build187/surfaces/after/`. Основа — frozen `artifacts/settings2-rework/build186-final-source`, успешная сборка 186 / remote `549187f4fbedb4a42b8e2ff27c757eae7662ca94`. Frozen и upstream не изменялись. Для пяти изменяемых владельцев исходные байты также совпадают с соседним source tree; before/after hashes записаны в `artifacts/settings2-build187/surfaces/source-checks.json`.

## Подтверждённая первопричина

`Display/ViewController` уже передаёт `jerkgramSettingsScope` и `jerkgramSettingsBackdropProvider` при push/present. Он же отвечает за единственный общий backdrop, визуальную ревизию, отложенную актуализацию скрытых экранов и удаление backdrop из hierarchy после ухода. Этот механизм не заменяется.

Проекция `PresentationTheme.jerkgramSettingsSurfaceTheme` применялась в `ItemListControllerNode`, но **не** в двух native владельцах выбора:

- `ContactMultiselectionController` получает raw PresentationData; дочерний `ContactListNode` ещё раз самостоятельно подписывается на raw `params.updatedPresentationData` либо sharedContext.
- `PeerSelectionControllerImpl` получает raw PresentationData. Его `PeerSelectionControllerNode` уже умеет передавать собственный presentationDataPromise в контакты/поиск, однако в promise попадала непроецированная тема.

Поэтому native navigation glass и общий фон уже работали, а `ContactListNode.backgroundColor`, ContactsPeerItem.backgroundNode, ChatListNode и search background брали непрозрачные цвета обычной темы. Включение additional blur этого не исправляет: непрозрачная поверхность находится поверх существующего материала.

В ContactMultiselectionControllerNode штатный `updatePresentationData` менял только фон host. Ветка `.chats` и immutable theme native token editor не обновлялись; это оставляло старые цвета при изменении темы или OFF.

## Изменения

| Оригинальный файл / компонент | Интеграция | Прямое переиспользование / необходимая адаптация |
|---|---|---|
| `Display/Source/ViewController.swift` | Существующие `jerkgramSettingsVisualStateUpdated`, `jerkgramSettingsSurfaceActive`, наследование scope | **Без изменений.** Используются уже имеющиеся callbacks и единый material/provider. Новых observers, global hooks и blur views нет. |
| `TelegramUI/Sources/ContactMultiselectionController.swift` | Override штатного surface callback, исходная presentation subscription, loadDisplayNode | Сохраняется raw owner feed; effective тема вычисляется существующим общим projector. **Один** effective Promise передаётся в native ContactMultiselectionControllerNode, ContactListNode и новые searchResultsNode. Выбор пользователей, режимы, фильтры, лимиты и result не меняются. |
| `TelegramUI/Sources/ContactMultiselectionControllerNode.swift` | Native updatePresentationData | Ветка chats вызывает существующий ChatListNode.updateThemeAndStrings. Контактные/search ветки обновляются из общего feed. Token editor получает новую тему через узкий native API. Геометрия, прокрутка и группировка не переписаны. |
| `TelegramUI/Components/PeerSelectionController/Sources/PeerSelectionController.swift` | Override существующего surface callback + исходная subscription | Raw feed хранится отдельно от effective. Штатный updateThemeAndStrings передаёт проектированную тему в PeerSelectionControllerNode, который уже распространяет её через presentationDataPromise в контакты/поиск, а в ChatListContainerNode — через updatePresentationData. |
| `TelegramUI/Components/Chat/EditableTokenListNode/Sources/EditableTokenListNode.swift` | Новый updateTheme | Сохраняет UITextField, текст и selectedTokenId. Обновляет native placeholder/text/keyboard colors. Декоративные token views сразу пересоздаются существующим updateLayout из последнего native layout input (tokens/width/insets); ждать typing/rotation или нового parent layout не требуется. Поле и selectedTokenId сохраняются; значения выбранных peers не меняются. Нового редактора поиска нет. |
| `TelegramPresentationData/Sources/PresentationTheme.swift` | Существующий jerkgramSettingsSurfaceTheme | Общая material-проекция расширена на читаемые secondary/free/section/chat subtitle colors и translucent canvas fills. Используется **существующий** `JerkgramSettingsMaterialPolicy.cardAlpha` (dark .60 / light .70), itemAlpha сохранён. Для chatList используется native withUpdated вместо полного копирования constructor, остальные поля сохраняются. Guard OFF / Reduce Transparency возвращает исходный theme. |

Схема фактического потока:

```text
Settings native backdrop/provider + scoped revision
  → native picker owner (retained RAW → existing theme projector)
    → effective PresentationData
      → navigation + host
      → ContactListNode + ContactsPeerItem + section headers
      → ContactList search / ContactsSearchContainerNode
      → ChatListNode / ChatListContainerNode / native empty nodes
      → native token editor
```

`ContactListNode.swift:2075–2120` уже обновляет фоны, projection-dependent entry promise, permission empty state и section headers при новой теме. `ContactsSearchContainerNode.swift:658` уже обновляет тему entries, background/list и empty states. `ChatListContainerItemNode.swift:316` обновляет native list и emptyNode. Эти механизмы используются непосредственно; отдельных реализаций пустого состояния, строк пользователей или поиска не добавлено.

Пути существующих Jerkgram интеграций: perChat rules из JerkgramDataAndBackupController вызывает makePeerSelectionController; добавление исключений из JerkgramGhostExceptionsController вызывает makeContactMultiselectionController. Оба уже передают scope через native push/present. Изменять их для материала не требуется.

## Контрастность и границы изменения

Прежний projector делал canvas полностью clear и сохранял полупрозрачные secondary colors стандартной темы. На светлом участке фона тёмной темы это не даёт тексту стабильной опоры. Теперь native background fills используют существующую общую cardAlpha-политику; secondary/free/header/chat subtitles получают primary RGB с alpha .94, placeholder .82. Цвета accent, disabled, destructive и semantic selection сохраняются.

Это изменение общей темы, разрешённое для принятых экранов. Композиции Main/Premium/Protected/Media/Interface, SceneKit, размеры секций, размеры шрифтов, corner radius и spacing не изменены. Native поверхности могут накладывать собственные translucent fills; их суммарную непрозрачность требуется оценить на iPhone. Статическая проверка источника не доказывает, что материал визуально достаточно заметен на конкретном wallpaper.

## OFF и отсутствие побочных изменений

- Оба контроллера сохраняют **непроецированные** входные PresentationData. Повторная проекция никогда не строится из предыдущей effective темы.
- Когда OFF / master OFF / Reduce Transparency, существующий surfaceActive становится false, projector возвращает исходную theme identity, callback передаёт её обратно во все native descendants.
- Существующий Display/ViewController удаляет backdrop; новых представлений, требующих отдельного удаления, нет.
- Скрытый owner продолжает пользоваться имеющейся dirty revision и актуализируется перед показом. Новых подписок на NotificationCenter нет.
- Обычный выбор контактов вне Settings scope остаётся на raw теме.
- Новых UserDefaults, настроек, persistence, runtime-policy изменений, миграций или глобальной модификации sharedContext нет.
- Shared ItemListSwitchItem, ItemListNeighborFacet и GhostBase controller не изменялись.

## Проведённые проверки

На временном read-only overlay frozen + пяти after-файлов выполнен существующий `tests/test_jg131_wave1_visual.py`: **9 passed, 1 skipped** (Swift compiler unavailable). Он проверяет guard/revision, hidden dirty lifecycle, удаление attached backdrop, сохранение native lease/provider, Reduce Transparency. Проверено отсутствие новых observer/blur constructors в added lines. Сохранены before/after hashes.

Swift/iOS compilation не выполнялась: по условию нет сборки и публикации, в текущем окружении нет Swift compiler. Новые вызовы сверены с исходниками: PresentationData.withUpdated(theme:), PresentationThemeChatList.withUpdated, public ChatListNode.updateThemeAndStrings и существующий open Display callback. Это проверка API на уровне источников, не доказательство успешной компиляции.

## Обязательные регрессионные проверки на устройстве

1. В ON открыть perChat rules, добавление ghost exceptions, пользователей и группы. Сравнить host/list/row/header/search/result/empty/navigation поверхности: не должно оставаться непрозрачной чёрной части.
2. В светлой и тёмной теме проверить светлые/тёмные участки avatar/wallpaper: вторичные подписи, section header, значения, placeholder, no-results и permission state.
3. С уже введённым поиском и выбранными tokens переключить theme / ON→OFF→ON. Текст, selection ids и порядок tokens должны сохраниться, а фоны/цвета должны восстановиться.
4. Открыть обычный выбор контактов из чата вне Settings: оформление не должно становиться settings-translucent.
5. Скрыть selector, изменить настройку в другом доступном owner, вернуться; проверить dirty revision и отсутствие старой темы/дополнительного backdrop.
6. Reduce Transparency ON, затем OFF; повторные push/pop, cancel, empty search, no contacts permission, rotation и увеличенный текст.
7. Сверить принятые Main/Premium/Protected/Media/Interface: только общая контрастность/тема, без изменения композиции и анимаций.

Runtime/визуальная приёмка остаются неподтверждёнными без физического iPhone.

## Исправление после независимого review

Подтверждён дефект первой after-версии: updateTheme удалял token views, а обычная presentation subscription не обязана вызвать containerLayoutUpdated. Поэтому chips могли исчезнуть до следующего ввода или rotation даже при OFF. Исправлено в том же native EditableTokenListNode: updateLayout сохраняет последние tokens/width/insets; updateTheme немедленно повторяет native updateLayout после смены темы. Это не вызывает theme callback рекурсивно. UITextField, text, selectedTokenId и controller peer selection не пересоздаются. Если layout ещё никогда не был, существующих chips тоже ещё нет; первый обычный layout получает актуальную тему.

Проверка источника подтверждает синхронный replay в updateTheme; runtime требует проверки на iPhone: выбрать несколько peers, выделить chip, оставить текст поиска, изменить светлую/тёмную тему и ON/OFF без ввода/rotation; chips должны оставаться видимыми и выбранными.
