# Независимая проверка core/after

Проверено 28.11.2026. Сравнивались изолированные файлы `artifacts/settings2-rework/core/after` с frozen `artifacts/settings2/published-build185-source`; объявления native API сверялись с соседним `analytics-v3-source-13.2`. Root-owned файлы не изменены. Номера строк относятся к снимку до исправлений владельца. Swift/iOS SDK отсутствуют: ниже проверка исходников, не подтверждение компиляции или runtime.

## Ошибки компиляции

**P1 — `ItemListPeerItemNode` не имеет свойства `item`.** В новом `ItemListPeerItem.swift` строки ~1694 и ~2180 используют `strongSelf?.item?.inlineDisclosureAction?()` / `self.item?.inlineDisclosureAction?()`. Текущий item находится в `private var layoutParams: (ItemListPeerItem, ListViewItemLayoutParams, ItemListNeighbors, Bool)?` (~779), записывается на ~1340. `ItemListRevealOptionsItemNode` (`ItemListEditableItem.swift`) и его `ListViewItemNode` не определяют item. Точные замены:

- `strongSelf?.layoutParams?.0.inlineDisclosureAction?()`;
- `self.layoutParams?.0.inlineDisclosureAction?()`.

Не добавлять второе хранилище item: native владельцем остаётся layoutParams.

Других определённых несовпадений сигнатур в просмотренных изменениях не найдено. Это не результат typecheck.

## Состояния, доступность и ownership

**P2 — disclosure уничтожает native Delete/More VoiceOver actions.** Блок нового peer disclosure (~1692) присваивает `accessibilityCustomActions = [expandAction]`. Native код выше (~1359–1377) уже сформировал действия из `revealOptionsAccessibilityCustomActions(peerRevealOptions)` и contextAction. В результате пользователь VoiceOver теряет удаление. Дополнительно disclosure action остаётся доступным при `button.isHidden` (editing/revealed), а ветка удаления inline кнопки не очищает этот action. Кэш native `accessibilityActionNames` не замечает изменения disclosure, так что просто удалить второе присваивание в одной ветке недостаточно.

Точное направление исправления: добавить label disclosure в **существующий** native `accessibilityActionNames` и туда же при сборке массива добавить disclosure custom action; учитывать наличие action и допустимость editing/revealed. Во всех состояниях должен сохраняться native Delete/More; action читает актуальный `layoutParams?.0`, захват node weak. Удалить второе присваивание массива в inline UI-блоке. При переходе к обычному peer должен обновиться ключ и восстановиться массив без disclosure.

**P2 — кнопка disclosure видна во время начала свайпа до обновления item.** Сейчас `isHidden` синхронизируется только при apply с `item.editing.revealed`. Сам native reveal меняет `isRevealOptionsActive`/`isNextRevealOptionsActive` и `revealOptionsActiveStateUpdated` без гарантированного немедленного state roundtrip. Это риск конфликтующего tappable контрола над reveal surface. В native override `revealOptionsActiveStateUpdated` синхронизировать видимость/доступность inline кнопки с актуальным reveal state и editing; также запретить handler, когда она скрыта. Требует проверки свайпа на устройстве; по исходникам это не подтверждённый визуальный дефект.

**Жизненные циклы callback проверены.** UIButton target-action не создаёт дополнительного strong closure cycle. Новые accessibility actions используют weak node. Preview `configurePreviewNode = { [self] ... }` намеренно удерживает внешний immutable wrapper: native item хранится в node, wrapper не хранит native item, target.action ссылается на wrapper weak. Обратного сильного ребра в этом адаптере не найдено. GhostExceptions `presentImpl`/`pushImpl` удерживают controller weak, subscriptions лежат в DisposableSet и освобождаются через afterDisposed. Не требуется заменять `[self]` на weak в configure: иначе wrapper исчезнет после `nativePreview()` и edit-history станет неработоспособной.

## Проверка SwitchNode API и исключений

`self.switchNode.calculateSizeThatFits(.zero)` допустим: switchNode имеет тип `ASDisplayNode & ItemListSwitchNodeImpl`, метод есть в ASDisplayNode; обе конкретные реализации его override.

- `Display/Source/SwitchNode.swift`: iOS26 — 63×28; ранее — 51×31.
- `SwitchNode/Sources/IconSwitchNode.swift`: 51×31.
- Расчёт вынесен до async closure, native width используется с trailing 15pt, текстовым зазором 8pt и дополнительным independent target 44pt. Ошибки API в этом изменении нет.
- Реальная frame в apply по-прежнему измеряется через UISwitch.bounds/sizeToFit. Для каждого поддержанного runtime нужно проверить совпадение с calculateSizeThatFits; source-only проверка это не доказывает.

GhostExceptions native `ItemListPeerItem` initializer, `.disclosure("")`, `ItemListSwitchItem(... text:, maximumNumberOfLines:0, updated:, action:)`, `ItemListActionItem` соответствуют настоящим объявлениям. Fallback `ItemListDisclosureItem(... inlineDisclosureExpanded:)` соответствует frozen API (параметр последний, после action).

Трёхсоставная семантика сохранена: ON → `.suppress`, OFF → `.allow`; inherited value берётся через `policy.configuredValue`, без ошибочного применения masterEnabled к отображаемому флагу; отдельный reset → `.inherit`. `JerkgramGhostModePolicy.update` удаляет inherit из overrides, не записывает фиктивный bool, игнорирует presence/scheduledSend. Новые peer до первого override являются draft и после закрытия экрана не сохраняются; это явно описано в коде и соответствует storage модели. Reset последнего override также убирает peer из persistent map, хотя текущий экран держит его draft до закрытия. Сохранение/повторное открытие нужно проверить фактически.

## ThemeSettingsChatPreviewItem adapter

Конструктор с `fontSize`, `chatBubbleCorners`, `wallpaper`, `nameDisplayOrder`, `messageItems` совпадает с native объявлением. `sampleMessages()` возвращает `[EngineMessage]`, обе новые hook-свойства находятся в том же SettingsUI module; public API не нужен. Вызовы `makeChatMessagePreviewItem` совпадают с прежними вызовами в native owner. Изменение проверки currentNodes.count предотвращает выход за границы при включении/выключении deleted preview. Удаление старых message nodes в apply корректно для смены количества. Стандартные theme previews продолжают старую ветку, поскольку previewMessages nil.

Native node lifecycle исполняет asyncLayout на main queue, поэтому новые операции с UIView в configure hook не переносятся на фон. Strong ownership wrapper описан выше. Реальное оформление сообщений, replies, wallpaper background, neighbors и masks остаются у native владельцев. Нет оснований заявлять визуальное совпадение без simulator/device.

## Пропуски scope: форматирование и обрезание строк

**P1 по приёмке — spoiler в выборе стиля не реализован native renderer.** В GhostBase `ghostBaseSendStyleAttributedText` (~225) нет spoiler case; `GhostBaseSendStylePageEntry.item` (~3006) до сих пор показывает обычный `ItemListDisclosureItem` с NSAttributedString, значит пункт spoiler — просто текст. `.selector` также принудительно передаёт `"normal"` для spoiler, `.stylePreview` использует тот же plain helper. Удаление `#` исправляет подмену текста, но не выполняет требование о настоящем отображении spoiler. Entity `.Spoiler` в **другой** функции построения отправляемого сообщения не рисует spoiler в picker. Нужен shared native entity text renderer с dust/spoiler механизмом (или реальный native message preview строки выбора) и mapping настоящего MessageTextEntity.Spoiler. Один NSAttributedString attribute без соответствующего renderer эффекта недостаточен.

Обнаруженные места, оставшиеся с title=1 line, если не добавить attributedTitle/native multiline API:

| Владелец / route | Место в текущем core или frozen | Необходимое исправление |
|---|---|---|
| GhostBase `ghostDisclosure` | core ~1330 | Дать attributedTitle для длинного «Другие действия»/исключений: native ItemListDisclosureItem использует 0 строк только при attributedTitle != nil. |
| GhostBase `downloadBoost` | core ~1403 | Уже `.multilineDetailText` для label, но title по-прежнему без attributedTitle. Исправить title независимо от label. |
| GhostBase `aboutChannel` fallback | core ~1494 | title без attributedTitle, preview label `.text`; ныне `.about` использует researchAction, так что это retained fallback, не подтверждённая активная route. Или исправить retained owner, или документировать что недостижим. |
| GhostExceptions unavailable peer | core ~122 | Fallback title `Недоступный чат · Int64` останется одной строкой; добавить attributedTitle. |
| GhostExceptions reset/remove actions | core ~133/~137 | ItemListActionItem имеет hard-coded maximumNumberOfLines:1, multiline API отсутствует. Нужен общий opt-in maximumNumberOfLines параметр с default1 либо ItemListDisclosureItem с attributedTitle и без arrow для этих действий. Не уменьшать шрифт. |
| JerkgramStarsEditorController | frozen ~60/~67/~84 | Preview title/status одна строка; toggle default maximumNumberOfLines1 и action nil (row tap не переключает); preset ItemListActionItem1 строка. Другой агент должен применить изменения ко всем этим веткам нового editor. |
| JerkgramGramEditorController | frozen ~60/~68/~85 | Те же preview/toggle/preset ограничения. Проверять именно итоговую переработанную копию, не только core. |
| JerkgramDataAndBackupController | frozen ~71/~79/~86/~94 | summary и action disclosure title/value однострочные, включая retention «Без ограничений»; toggle default1, row action nil; plain action item1. Это отдельный storage owner, core сам его не исправляет. |

Остальные активные GhostBase `.toggle`, `.inlineToggle`, `.telemetryToggle` получили maximumNumberOfLines0 и row actions; `.disclosure`, `.aboutValue`, `.selector`, `.researchAction`, `.valueDisclosure` получили attributedTitle. `.stylePreview` также имеет attributedTitle. `GhostBaseSendStylePageEntry.option` и reuse для download speed имеют attributedTitle и поэтому не однострочные, хотя spoiler семантика не выполнена. Stars/GRAM input rows остаются single-line по смыслу ввода чисел; это отдельная проверка длинного значения, не повод превращать поле в textarea.

## Граница доказательств

Ни компиляция, ни iOS26 UI, ни VoiceOver, ни actual channel transitions здесь не запускались. Требуется после правок typecheck/build на macOS, открытие всех Jerkgram routes и вложенных editors, проверка deletion/expansion VoiceOver при раскрытии/свайпе/edit mode, всех toggle row taps и inherit-reset с повторным входом, spoiler picker, длинных значений при узком экране/крупном тексте и смене тем.

## Поставленное исправление предпросмотра выбора стиля

Новый изолированный файл: `artifacts/settings2-rework/core-review/after/submodules/SettingsUI/Sources/Jerkgram/JerkgramSendStylePreviewItem.swift`.

Это один настоящий outgoing EngineMessage в полном `ThemeSettingsChatPreviewItem`. Текст локализованными `sendStyleExamplePrefix + sendStyleExampleBody`; UTF-16 range выделяет только body. Выбранные стили превращаются в настоящие MessageTextEntity `.Bold`, `.Italic`, `.Code`, `.Strikethrough`, `.Underline`, `.Spoiler`, упакованные в `TextEntitiesMessageAttribute`. Style-specific stableVersion позволяет native update увидеть изменение при неизменном preview message id. Никаких публикаций сообщения или записи его в Postbox нет. Спойлер рисует и раскрывает штатный `ChatMessageTextBubbleContentNode` (его requestDisplayContentsUnderSpoilers/updateDisplayContentsUnderSpoilers), нативному node разрешено взаимодействие; overlays и ContextMenuActionItem entities не применяются. Реальный tap/reveal ещё требует runtime проверки.

Точная интеграция владельцем GhostBase:

1. Скопировать новый файл по source-relative пути. SettingsUI Swift glob включит его; новых build deps не требуется сверх уже используемых root ThemeSettingsChatPreviewItem/message preview deps.
2. В `GhostBaseSendStylePageArguments` добавить `let context: AccountContext`, параметр `init(context: AccountContext, select: ...)`, присвоение. Обновить оба вызова (send-style controller и download-boost controller): передать существующий context.
3. В `GhostBaseSendStylePageEntry` добавить `case preview(String)`. В stableId вернуть −1 для preview, 0…6 оставить option. В == обработать preview/preview сравнением style, option/option как раньше, default false. Section оставить 0.
4. В `item(...)` case `.preview(style)` вернуть `JerkgramSendStylePreviewItem(context: arguments.context, presentationData: arguments.context.sharedContext.currentPresentationData.with { $0 }, style: style, sectionId: self.section)`.
5. Только `ghostBaseSendStylePageEntries(selected:strings:)` возвращает `[.preview(selected)] + styles.enumerated().map { ... }`. Download-boost вручную собирает свои option entries, поэтому preview туда не попадёт. Не добавлять по отдельному bubble на каждый option.
6. Option остаётся компактным текстовым выбором стиля с галочкой и существующей типографикой. Удалённые `#` не возвращать. Строка выбранного spoiler на предыдущей странице может оставаться читаемым названием «Спойлер»; настоящий пример выбранного форматирования теперь находится в picker. Старую `.stylePreview` можно убрать из основного списка, если она дублирует/показывает spoiler открытым обычным текстом; один dynamic native preview в picker — основной механизм.

Объявления сверены: `MessageTextEntityType` в `SyncCore_TextEntitiesMessageAttribute.swift`, `stableVersion: UInt32` в `Postbox/Message.swift`, конструктор native ThemeSettingsChatPreviewItem и его новые root hooks. Typecheck/build не выполнялся.
