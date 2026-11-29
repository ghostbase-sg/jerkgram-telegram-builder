# Независимая проверка surfaces и ghost-storage — Build 187

29.11.2026. Проверены isolated `surfaces/after` и `ghost-storage/after` против frozen186 (native owners без отдельной frozen-копии — против read-only соседнего upstream). Исходники этих владельцев не редактировались. Текущий логотип не менялся и находится вне задачи. Ни Swift/iOS build, ни runtime UI здесь не запускались.

## Найденные и исправленные владельцем проблемы

1. **Swift argument order, PresentationTheme.swift.** Новый `list.withUpdated` передавал `sectionHeaderTextColor/freeTextColor` перед `itemBlocksBackgroundColor/itemModalBlocksBackgroundColor/itemHighlightedBackgroundColor`, нарушая фактическую сигнатуру native метода (~555). Находка передана root. Последняя версия `surfaces/after` повторно прочитана: аргументы переставлены в верный порядок.
2. **Default-OFF theme update: исчезновение выбранных token chips.** `EditableTokenListNode.updateTheme` удалял tokenNodes, но обычная смена presentationData не обязана вызывать parent containerLayoutUpdated. Находка передана root. Последняя версия повторно прочитана: добавлены `lastLayoutInput` и немедленный replay настоящего `updateLayout` после смены theme, поэтому для восстановления чипов не требуется ввод/поворот устройства. SelectedTokenId, text field и модель выбранных peer не пересоздаются.

После этих исправлений других определённых ошибок сигнатур/обязательных аргументов в просмотренных изменениях не найдено. Это вывод проверки исходников, не typecheck.

## Проверенные API и состояния OFF

- `PresentationThemeList.withUpdated` и `PresentationThemeChatList.withUpdated` реально объявлены и содержат используемые поля; последние вызовы соблюдают порядок.
- `Display.ViewController.jerkgramSettingsVisualStateUpdated` — open hook; `jerkgramSettingsSurfaceActive` — public scoped policy. Overrides ContactMultiselectionController и PeerSelectionController допустимы и используют сохранённый входной presentation feed вместо проекции уже изменённого локального theme.
- `jerkgramSettingsSurfaceTheme(enabled:false)` возвращает `self` до преобразования. Outside-settings controller не активирует projection; OFF восстанавливает theme входного owner feed. Новый фон — alpha canvas из общего material policy, не отдельный blur renderer.
- `ChatListNode.updateThemeAndStrings(theme:fontSize:strings:dateTimeFormat:nameSortOrder:nameDisplayOrder:disableAnimations:)` соответствует действительной native сигнатуре. Contact node получает тот же projected feed для contacts/search и прямой update chats. Native ContactListNode уже инициализирует собственный presentationDataPromise исходным initial value: пустой внешний Promise на начальном этапе не создаёт readiness deadlock.
- `EditableTokenListNode` использует существующие UITextField/placeholder/font/theme APIs. После исправления replay выбранные токены сохраняются при theme смене и OFF.
- Новые storage API имеют defaults (`isReadOnly:false`, `decimalSeparator:"."`); старые Telegram вызовы остаются selectable, с прежними действиями. Новый Jerkgram overview явно включает read-only legend. Checkbox actions блокируются и через touch, и native handler; данные для chart не фильтруются галочками. Сам cleanup callback и его scope не расширены.
- Pie ChartData.Item decimalSeparator имеет default и передаётся только в отображение процентов/tooltip/размеров. Native chart geometry и layout остаются у owner. Нет новых filesystem/data mutations в этих storage UI файлах.
- `ItemListSwitchItem.textAction` — optional nil по умолчанию, добавлен перед tag; существующие вызовы совместимы. Используется действительный native `HighlightTrackingButtonNode.highligthedChanged` (такое написание есть в Display). Текстовый target измеряется существующим TextNode; original row/switch update остаётся прежним. Handler проверяет enabled/displayLocked. При nil кнопка снимается; alpha восстанавливается.
- GhostExceptions ON/OFF по-прежнему записывает `.suppress/.allow`, reset subtitle — `.inherit`. Флаги presence/scheduledSend исключены; master OFF не включается ни refresh, ни reset. `policy.reload` только читает/cache, не делает UserDefaults.set: цикл notifications от refresh не найден. Чтение после didChange вынесено на main queue за пределы lock; observers снимаются в deinit и имеют weak controller. Сильного callback cycle в просмотренных новых ветках не найдено.

## Остаточные runtime-проверки

- Проверить actual hit testing compact reset subtitle и отдельного UISwitch/row на физическом устройстве/VoiceOver: source не доказывает отсутствие двойного action от жестов ListView.
- Read-only StorageCategoryItemComponent всё ещё строит custom action Select для случая наличия subcategories, хотя handler no-op. В текущем Jerkgram overview все `subcategories: []`, поэтому активный экран не затронут. Если read-only режим позднее распространить на вложенные категории, custom actions тоже нужно убрать при isReadOnly.
- Контраст secondary text на светлых участках исходного backdrop не измерялся; alpha canvas и поднятая alpha текста не заменяют визуальную проверку разных фонов/тем.
- Проверить OFF, системную смену темы с выбранными контактами, текущий поисковый запрос/токены, списки/пустые состояния поиска и навигацию; стандартные Telegram selectors вне Settings должны остаться без проекции.
- Реальные очистка/импорт/восстановление и scheduler/retention semantics здесь UI review не подтверждаются.

## Исполненные Linux archive checks

**Реальный C extractor.** Команда:

`python3 tests/settings2_archive_native/check_bounded_zip.py --source-root ../analytics-v3-source-13.2 --prepared-root artifacts/settings2-rework/build186-final-source`

Exit 0: `PASS real pinned MiniZip bounded extraction: safe files, paths, types, collisions, count, declared/actual budgets, NUL and CRC`. Проверялся actual frozen186 `JerkgramBoundedZip.m`, компилируемый системным C compiler с pinned upstream MiniZip. Дубликат имени в отрицательном fixture намеренно вызывает Python zipfile UserWarning; это не провал проверки.

**Реальный SQLCipher schema/transaction SQL.** Команда:

`python3 tests/settings2_archive_native/check_profile_archive.py --source-root <temporary read-only symlink overlay> --sql-only`

Overlay содержит frozen186 `JerkgramProfileHistoryStore.swift` и pinned upstream `submodules/sqlcipher`. Exit 0: `PASS actual pinned SQLCipher prepared schema, identity uniqueness and transactional rollback SQL (not Swift codec execution)`; encrypted DB header также проверен fixture. Runner явно сообщил `SQL-only probe requested; Swift codec execution NOT RUN`.

**Существующий archive/storage source contract.** `check_storage_safety.py --contract-only` прошёл на frozen186 и на временном overlay с новым187 ArchiveFlowController + неизменными frozen186 JerkgramCore owners. Это проверка исходников/порядка validation, не исполнительный Swift тест.

В собственном187 ArchiveFlowController data/validation/merge части побайтно равны186 после обратного применения только документированных UI picker edits (отдельно подтверждено wallet-import/verification.json). Поэтому C/SQL результаты относятся к неизменным archive data owners и не доказывают UIKit dismissal или успешный импорт реального архива на iPhone.

Swift codec executable fixtures не запускались: swiftc отсутствует. Большие исторические suites и rebuild не запускались. Реального UI/runtime успеха этот review не заявляет.
