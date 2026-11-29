# Build 187 — компактное наследование и категории хранилища

База: успешный Build 186, remote `549187f4fbedb4a42b8e2ff27c757eae7662ca94`, frozen `artifacts/settings2-rework/build186-final-source` (только чтение). Изолированная реализация: `artifacts/settings2-build187/ghost-storage/after/`, пять source-relative Swift-файлов. Root pipeline, `GhostBaseSettingsController`, `ItemListNeighborFacet` и принятые экраны не изменялись.

## Исключения режима призрака

Непосредственно переиспользованы `ItemListSwitchItem` / `ItemListSwitchItemNode` из `submodules/ItemListUI/Sources/Items/ItemListSwitchItem.swift`: тот же TextNode.asyncLayout заголовка/подписи, SwitchNode с фактическим native size, маски, separators, disabled state, whole-row action и accessibility. Новый renderer строки не создавался.

Добавлен **opt-in** параметр `textAction: (() -> Void)? = nil` в конец существующих опций и перед `tag`. Для старых вызовов без него поведение не меняется. Измерение подписи по-прежнему выполняет оригинальный TextNode; существующий `HighlightTrackingButtonNode` создаёт отдельную область нажатия непосредственно поверх измеренной подписи и её нижнего внутреннего отступа. Область не заходит на заголовок или switch. `textAction` не заменяет `action` строки и `updated` переключателя. При reuse подписи без action кнопка удаляется. Disabled/locked состояние проверяется и перед обработкой action. У кнопки собственный native accessibility label/trait.

`JerkgramGhostExceptionsController.swift` теперь создаёт ровно одну native switch row для каждого flag:

| Persisted состояние | Подпись | Switch | Нажатие подписи | Нажатие строки/switch |
|---|---|---|---|---|
| inherit | Серая «По общей настройке» | Текущий configured global value аккаунта | Обычная область строки, reset action отсутствует | Записать индивидуальное противоположное значение |
| suppress | Синяя «Использовать общую настройку» | On | Удалить override только этого flag | allow |
| allow | Синяя «Использовать общую настройку» | Off | Удалить override только этого flag | suppress |

Полноразмерные `.resetFlag` entries полностью удалены. Три состояния не сведены к Bool. Источник истины остаётся `JerkgramGhostModePolicy.update`, где inherit удаляет ключ, а suppress/allow сохраняют true/false для конкретного аккаунта/peer/flag. Семь разрешённых peer flags сохранены. Presence и scheduledSend не добавлялись в peer overrides и остаются в исходной области действия.

Обнаруженная причина устаревшего inherited switch: прежняя map-closure читала `policy.configuredValue`, но global values не входили в `GhostExceptionsState`/ValuePromise. Изменение общего значения само по себе не давало нового state. Теперь state содержит `inheritedValues`, используемый для отрисовки; отдельный controller refresh делает reload политики и обновляет globals/overrides при `viewWillAppear`, `UserDefaults.didChangeNotification` и возврате приложения на передний план. После собственного override также обновляется snapshot. Explicit overrides не пересчитываются из globals. Новые peers без конкретного override остаются временными drafts, как в Build 186.

Observer делает асинхронный переход на main queue перед reload: `policy.update` держит NSLock во время UserDefaults.set, поэтому синхронное повторное чтение из notification могло бы заблокировать тот же lock. Это диспетчеризация после завершения записи, без таймера или искусственной задержки. Observer tokens удаляются при deinit.

## Категории хранилища

Повторно сопоставлены оригинальные `StorageUsageScreen.swift` (построение chart/total/categories), `PieChartComponent`, `StorageCategoriesComponent`, `StorageCategoryItemComponent`, а также принятая адаптация Build 186. Кольцевая диаграмма, проценты на сегментах, AnimatedText center total, palette, segment tooltip, list scrolling и cleanup callback сохранены.

Минимальные опции `isReadOnly: Bool = false` и `decimalSeparator: String = "."` добавлены в оригинальные категории/строки. Оригинальный Telegram cache screen без этих опций сохраняет selection layout и семантику. Jerkgram overview использует `isReadOnly: true`:

- Заголовок категории получает всю ширину текстовой области. Процент и размер переходят на отдельную нижнюю строку: процент слева, размер по правому краю. Они больше не отнимают ширину у длинного названия и не стоят вплотную к нему.
- Высота выводится из измеренного заголовка/нижней строки. Сохранены исходные 16pt vertical padding, 4pt title/value spacing и исходные list safe insets, без уменьшения шрифта.
- Вместо галочек оригинальный CheckLayer выводит сплошной цветовой marker: check stroke совпадает с fill. Это тот же native layer, а не новая диаграмма или новая строка.
- Legend rows не принимают selection taps; accessibility trait — staticText, а не selected button. Имеющаяся сегментная подсказка диаграммы остаётся информационной.
- Удалено состояние `deselected`; диаграмма и центр всегда показывают полный измеренный объём. В UI больше нет visual permission/selection, которое могло бы означать «очистить выбранные категории».

Кнопка по-прежнему вызывает ровно прежний `component.cleanup`. Очистка применяет существующие сроки/лимиты ко всем canonical events и сохранённым native media; profile SQLCipher не удаляется. Описание теперь начинается с «Диаграмма показывает все локальные данные» и сохраняет точное ограничение области очистки. Ни массового удаления, ни нового profile cleanup не добавлено.

### Форматирование

Один decimalSeparator проходит в native category sizes, проценты легенды, tooltip size/percent, белые проценты сегментов и AnimatedText total. Единицы берутся из `PresentationStrings` через оригинальный `dataSizeString` / `DataSizeStringFormatting`, а не из добавленных вручную MB/GB. `PieChartComponent.ChartData.Item` имеет новый параметр с исходным default ".", поэтому другие cache chart consumers не меняются.

`JerkgramStorageOverviewView.update` принимает опциональный `decimalSeparator: String? = nil` перед `cleanup`. Предпочтительно передавать `presentationData.dateTimeFormat.decimalSeparator` из root controller/header; если этого аргумента нет, fallback соответствует Locale выбранного языка приложения (`strings.baseLanguageCode`), а не жёсткой точке. Root уведомлён об API. Внешний controller также содержит profile DB/WAL info на ByteCountFormatter и literal MB/GB policy labels; их общая локализация координируется root, чтобы не менять один файл параллельно с исправлением import flow.

### Профильная история

Проверено по frozen Build 186: `JerkgramLocalStorageMeasurement` считает `jerkgram-profile-history` отдельной категорией, включая database/WAL/SHM; native/канонические media считаются отдельно. `JerkgramDataAndBackupController` cleanup вызывает canonical retention engine и `jerkgramCleanupPreservedNativeMedia`, не SQL profile DELETE. Таким образом, утверждение об отдельном хранении/отсутствии profile deletion этой кнопкой соответствует вызовам исходника. UserDefaults/старый глобальный observer не становятся account-local файлами от появления диаграммы. Нет доступа к данным владельца; точный размер конкретной БД и поведение реального архива не объявляются проверенными.

Import modal flow и export/import runtime находятся в зоне root. Эта адаптация не меняет файловый picker, формат архива, lease, retention defaults или существующие данные.

## Подтверждённые проверки

Выполнена структурная проверка пяти изолированных исходников и diff-added-line whitespace относительно regular-byte копий frozen source (часть frozen файлов — symlinks). Проверены:

- отсутствие resetFlag rows и сохранение whole-row/switch callbacks;
- opt-in default nil у subtitle action и отдельный subtitle-only target;
- snapshot configured globals, refresh hooks и отсутствие presence в peer flags;
- отсутствие deselected в overview, read-only original categories и неизменный cleanup callback;
- отсутствие `engine.resources.clearStorage` в адаптируемых компонентах;
- прохождение одного separator в native label/center/tooltip/segment formatting;
- default-поведение обычного StorageCategories/StorageCategoryItem оставлено прежним.

Это source contracts, не исполнение Swift/UIKit. В окружении не найден swiftc. Сборка, публикация и работа с пользовательским архивом не выполнялись.

## Оставшиеся runtime gates

Нужны физический iPhone и native renderer: blue subtitle reset не переключает row switch; whole-row tap не сбрасывает наследование; inherited/global update при возврате/смене общей настройки; restart и несколько peers/групп; VoiceOver, темы и увеличенный текст. Для storage — 320pt/широкий экран/safe insets, RU comma/EN dot и локализованные единицы, длинные названия/большие размеры/tiny fractions, zero/single/multiple categories, scrolling/tooltip/cleanup. Проверка реального архива, повреждённого файла, отмены и повторного import остаётся отдельным device gate. Ранее переданные исходные скриншоты недоступны как изображения в этом subtask; pixel-level сравнение и новое видео здесь NOT RUN. Успешной визуальной приёмки или native compilation не заявлено.

## Дополнительное независимое ревью Quick Reaction

По запросу root отдельно проверены root isolated `ReactionChatPreviewItem.swift`, AccountContext/SharedAccountContext bridge, native history helper и два SettingsUI адаптера. Обнаружены и по временно переданному ownership **исправлены только в root ReactionChatPreviewItem.swift**:

1. Custom sample creation предполагал синхронный callback `ChatMessageItemImpl.nodeConfiguredForParams`. Фактическая реализация всегда переносит completion на main queue; исходный loop пытался append sampleNode до callback и терял новые nodes. Теперь оба ListView create/update сначала вызывают `preparePreview`; indexed array/count собирает nodes исключительно из native completion, затем строится enclosing layout. Начальные размеры задаются из contentSize+insets, обновлённые — из возвращённого layout.
2. Sample mode передавал `isPreview:true`, но native `ChatMessageTextBubbleContentNode` явно вычисляет `edited: edited && !isPreview`. Для supplied samples теперь `isPreview:false`, исходный stock режим `isPreview: item.reaction == nil` сохранён.
3. Пустой longTap handler был установлен даже stock Quick Reaction. Сам факт handler меняет native recognizer: он отменяет соседние gestures и переходит в began. Теперь handler устанавливается только при supplied sample+longPress, иначе возвращается native nil; stock double-tap path сохранён.
4. Подготовленный wallpaper мог существовать до asyncLayout, из-за чего reference-equality guard не добавлял его в clippingNode. Attach теперь проверяет supernode; stock создание и sample подготовка используют один и тот же native wallpaper node.
5. Sample margins учитывают левый и правый native inset отдельно; stock параметры возвращаются без изменений.

Root отдельно уведомлён о последовательности context-menu dismissal перед history navigation. Эти presentation исправления находятся у root; другие root файлы reviewer не менял. AccountContext protocol/implementation сигнатуры совпадают; helper читает supplied in-memory GhostBaseMessageAttribute и использует существующий GhostBaseEditHistoryChatContents, без fallback в UserDefaults или записи тестовых сообщений.

В `artifacts/settings2-build187/ghost-storage/review/check_quick_reaction_guards.py` добавлены и выполнены source guards, привязанные к фактической async границе native ChatMessageItemImpl и native правилу скрытия edited marker. Проверены оба prepare call sites, callback-only collection, stock early return/gesture/reaction path, sample interaction/spoiler, совпадающая bridge signature и in-memory history. PASS; diff whitespace относительно frozen исходника PASS. Это не Swift compilation и не подтверждение долгого нажатия/навигации на iPhone. Ownership файла после исправления возвращён root.
