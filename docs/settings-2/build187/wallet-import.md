# Build 187 — внешнее открытие кошелька, QR, копирование и импорт

Подготовлены изолированные копии в `artifacts/settings2-build187/wallet-import/after/`:

- `submodules/SettingsUI/Sources/Jerkgram/JerkgramDonationController.swift`;
- `submodules/SettingsUI/Sources/Jerkgram/JerkgramArchiveFlowController.swift`;
- `submodules/LegacyMediaPickerUI/Sources/LegacyICloudFilePicker.swift` (расширение ownership согласовано с root).

База двух Jerkgram-файлов — frozen compiled `artifacts/settings2-rework/build186-final-source`. Native picker взят из `../analytics-v3-source-13.2/submodules/LegacyMediaPickerUI/Sources/LegacyICloudFilePicker.swift`: snapshot186 не содержит отдельной модифицированной копии этого owner. Frozen и upstream не изменены; root/pipeline/commit/build/publish не выполнялись. UI доказательства отделены от непроведённых физических тестов.

## P0: почему ton:// возвращает приложение во внутренний кошелёк

Гипотеза о global UIApplication swizzle не подтверждена. Проверен реальный путь:

1. `Telegram/Telegram-iOS/Info.plist` ~222–225 объявляет `CFBundleURLSchemes = ["ton"]`: Jerkgram/Telegram сам зарегистрирован в iOS как обработчик TON URI.
2. `Telegram/Telegram-iOS/Application.swift` переопределяет только sendEvent, не openURL/open. `AppDelegate.swift` applicationBindings.openUrl (~1333) тоже передаёт URI непосредственно в UIApplication.open.
3. Donation186 вызывает `UIApplication.shared.open(ton://transfer/...)`. iOS может выбрать **тот же Jerkgram**, поэтому success callback не означает переход во внешний кошелёк.
4. `AppDelegate.swift` при URL cold/warm entry и `openUrlWhenReady` принимает scheme ton. Ветви ~3207 и ~3580 вызывают `isTonTransferUrl`, затем `context.rootController.pushViewController(WalletSendScreen(... address: url.absoluteString))`.
5. Внутренний WalletSendScreen пушится под ещё открытой donation sheet. После закрытия шторки владелец и видит этот экран. Для этого пути не нужен swizzle или потерянный UIApplication completion.

Это подтверждённый по исходникам путь, согласующийся с наблюдением владельца; воспроизведение на устройстве в этой среде не выполнялось. AppDelegate, application bindings и global URL routing намеренно не меняются.

## Исправление внешнего открытия

QR остаётся стандартным `ton://transfer` для сканера совместимого TON-кошелька. **Кнопка больше никогда не открывает ton://**, включая fallback. Она использует `externalWalletURLs` той же выбранной валюты:

1. `tonkeeper://transfer/<recipient>` — установленный у владельца Tonkeeper;
2. `keeper://transfer/<recipient>` — актуальное имя URI scheme;
3. `https://app.tonkeeper.com/transfer/<recipient>` с `universalLinksOnly: true`;
4. `https://app.keeperwallet.com/transfer/<recipient>` с `universalLinksOnly: true`.

Для USDT на каждом шаге остаётся один query `jetton=<issuerMaster>`. Переключение между scheme/universal alias сохраняет recipient и token. Generic TON fallback запрещён. Open-chain защищён от повторного нажатия; при первом success дальнейшие попытки прекращаются. Проверка canOpenURL и новые LSApplicationQueriesSchemes не нужны. При отсутствии поддерживаемого внешнего обработчика остаётся локализованное объяснение «Не удалось открыть Tonkeeper», рабочее копирование и QR для другого TON-кошелька.

Шторка не создаёт/не пушит контроллер перевода, сохраняется при переходе во внешнее приложение и доступна после возврата. Новых транзакций, подписания, TonConnect-сессий, предустановленной суммы, BOC/bin/init/comment нет. UIApplication success подтверждает только принятие внешней ссылки системой; валюту/получателя в реальном wallet UI необходимо проверить вручную.

## Проверенные официальные реквизиты и ссылки

Повторно проверено 29.11.2026:

- [TON](https://ton.org/) определяет GRAM как native coin сети TON, прежде Toncoin. Не используется jetton с похожим названием.
- [TON deep links](https://docs.ton.org/onboarding/wallet-apps/deep-links) различает native `ton://transfer/<address>` и jetton query с master; amount опционален.
- [Актуальная документация Keeper/Tonkeeper](https://docs.tonconsole.com/tonkeeper/deep-linking/) подтверждает keeper:// и app.keeperwallet.com; прежние tonkeeper:// и app.tonkeeper.com сохранены как совместимые aliases, одинаковые path/query применимы к transfer/jetton. [Официальный tonkeeper/wallet-api](https://github.com/tonkeeper/wallet-api) помечен устаревшим и непосредственно ссылается на эту актуальную документацию; старый README не принят как единственный источник.
- [Issuer Tether](https://tether.to/en/supported-protocols/) даёт TON USDT master `EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs`.

Recipient обеих валют неизменен: `UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo`.

Ожидаемый QR GRAM:
`ton://transfer/UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo`

Ожидаемый QR USDT:
`ton://transfer/UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo?jetton=EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs`

У TON и USDT строк проверен CRC16 адреса, точное соответствие owner recipient/issuer master. Это не проверка владения адресом и не blockchain transfer.

## Native QR, пропорции и haptic

Сохранены SheetComponent host/environment/animateOut, SegmentedControlNode, ButtonComponent и реальный `QrCode.qrCode` → TransformImageNode. Валютные ресурсы Wallet/TransactionGram и Wallet/TransactionUsdt сохранены. Дизайн шторки не перестраивается.

| Оригинальный owner | Непосредственное переиспользование / адаптация |
|---|---|
| `submodules/TelegramUI/Components/Wallet/WalletReceiveScreen/Sources/WalletReceiveScreen.swift` `WalletReceiveSheetContent` ~1208 | Нативная компактная readable card width **216pt**, с width limit availableWidth−104; вместо прежней максимальной 256pt карточки. |
| Тот же owner `WalletReceiveQrComponent` ~269 | Нативный минимальный inset **6pt**; он увеличивается до **4 реальных QR-модулей**, вычисленных из moduleCount native qrCode signal. Quiet zone не уменьшается ради внешнего вида. |
| `submodules/QrCodeUI/Sources/QrCodeScreen.swift` `QrCodeComponent.View` ~675 | Нативный белый card treatment с **24pt cornerRadius**; оставлена прозрачность окружающей шторки, контрастные black-on-white модули. Radius взят из owner, не подобран произвольно. |
| `submodules/QrCode/Sources/QrCode.swift` | Тот же native генератор ECL Q, без центрального logo cutout. На смене валюты создаётся свежий TransformImageNode; устаревший signal не может остаться в другой валюте. moduleCount обновляется на main queue с защитой от reentrant layout. |
| `submodules/Display/Source/HapticFeedback.swift` | `HapticFeedback.success()` вызывается только после записи полного recipient в UIPasteboard и проверки прочитанного собственного значения. Повторное успешное копирование снова даёт отдачу; смена валюты/закрытие не вызывают её. |

Изначальные clipboard QR PNG (`/tmp/codex-clipboard-afa3e61a-0c0c-49ba-9eb9-681c154ac00b.png`, `/tmp/codex-clipboard-fb17a69e-ff55-4db7-b6c2-0b0d2497618b.png`) отсутствуют. В approved HTML donation содержит placeholder «Реквизиты не предоставлены», а не платёжный QR. Поэтому **декодирование оригиналов и равенство их payload не подтверждены**. CoreImage/native UI в Linux не запускался: декодировать сгенерированный здесь внешний QR вместо реального iOS QR и выдавать это за проверку original было бы неверно.

## Импорт: штатный picker и завершение двух презентаций

Подтверждённый source race: native `legacyICloudFilePicker` прежде вызывал `dismissImpl?()` и немедленно `completion(urls)`. При этом LegacyController.dismiss сначала анимирует wrapper, затем вызывает presenting proxy dismiss. В Archive completion валидация может завершиться и показать alert до окончания закрытия Files/legacy wrapper. Параметр `dismissed:` тоже прежде вызывался в начале async dismiss и не мог служить барьером.

В original native API добавлен opt-in `completionAfterDismissal: Bool = false`. Только оба Jerkgram import pickers передают true. Default path остальных клиентов и export не меняется.

В opt-in:

1. Delegate сохраняет selected URLs либо [] при cancel.
2. Если UIKit Files controller ещё presented, сначала завершается его реальное `dismiss(animated:completion:)`; уже идущий dismiss ожидается через `transitionCoordinator` completion.
3. Затем вызывается нативный LegacyController.dismiss(completion:), который завершает wrapper animate-out и presenting proxy removal. `UIViewController+Navigation.m` `UIViewControllerPresentingProxy.dismissViewControllerAnimated` вызывает completion после удаления native presentation.
4. Только после обеих стадий вызываются `dismissed()` и result completion. Flags исключают повторный dismiss и повторную доставку результата при совпадении delegate/didDisappear. Disappearance без выбора трактуется как cancel.
5. В Jerkgram private import facade один picker на presenter: повторный быстрый tap игнорируется до закрытия текущего. Gate освобождается для selected/cancel result, затем повторное открытие доступно.

Не добавлены искусственные задержки, новый UIWindow, свой UIDocumentPicker или замена штатного picker controller. Existing native lost-picker watchdog не менялся; новая логика не добавляет к нему таймеров. Новый параметр source-compatible (default false), SettingsUI продолжает зависеть от LegacyMediaPickerUI как раньше.

Архивная семантика не меняется. Проверка reversing only documented UI edits возвращает `JerkgramArchiveFlowController.swift` **побайтно** к compiled186: validation, bounded extraction, security-scoped access, SHA, account checks, confirmation, merge, rollback, import/export formats и настройки сохранены. Это доказывает scope правки, а не реальное восстановление архива.

## Проверки и обязательная физическая приёмка

`artifacts/settings2-build187/wallet-import/verification.json` содержит 11 прошедших source/invariant проверок и SHA256 трёх итоговых файлов: неизменность archive data-paths после обратного применения только UI правок, exact recipient/master + CRC16, отсутствие generic ton открытия/платёжных полей, success-only haptic, opt-in default, оба dismissal completion и отсутствие новых задержек.

Не проводились: Swift typecheck/iOS build, физическое открытие Tonkeeper, wallet form recipient/currency inspection, сканирование QR, haptic на устройстве, импорт реального тестового архива и первоначальное визуальное воспроизведение. Эти проверки нельзя заменить source success.

На iPhone требуется:

- GRAM/USDT: Tonkeeper открывается непосредственно; amount пустой, recipient точный, выбран native GRAM либо issuer USDT, не появляется внутренний WalletSendScreen после возврата/закрытия шторки.
- Установленный старый Tonkeeper и актуальный Keeper; отказ всех aliases и отсутствие кошелька; повторное быстрое нажатие.
- Декодировать оба **отрисованных** native QR и оригиналы владельца, сравнить с manifest URI выше; отсканировать настоящим кошельком. Проверить узкую ширину и контраст тем.
- Copy обоих состояний/повторное copy даёт один success haptic на успешную запись, закрытие/смена валюты не даёт haptic.
- Import: selected/cancel/interactive dismiss, повторное открытие, быстродействующий некорректный архив и ошибка валидации, валидный v2/v3 архив с тестовыми данными. Alert появляется после полного закрытия Files и wrapper; проверить целостность восстановления/отсутствие потери существующих записей. Export остаётся рабочим с прежним callback timing.
