# Native donation sheet integration

Payload: `scripts/settings2_payload/JerkgramDonationController.swift`.

Copy this payload to `submodules/SettingsUI/Sources/Jerkgram/JerkgramDonationController.swift` in the build checkout through the Settings2 installer. The SettingsUI source glob already includes that location. This task does not modify the read-only source checkout or the installer.

## Entry point and presentation

```swift
public func jerkgramDonationController(context: AccountContext) -> ViewController
```

From the Settings2 owner controller's support action:

```swift
controller.present(jerkgramDonationController(context: context), in: .window(.root), with: nil)
```

Use root-window presentation, as other Telegram action sheets do; do not push the returned controller onto the navigation stack. `Display.ActionSheetController` owns backdrop dismissal, entrance/exit animation, content scrolling, and the explicit native Close button.

## Exact dependencies

Imports map to these direct SettingsUI BUILD dependencies:

| Import | Bazel dependency |
| --- | --- |
| AsyncDisplayKit | `//submodules/AsyncDisplayKit:AsyncDisplayKit` |
| SwiftSignalKit | `//submodules/SSignalKit/SwiftSignalKit:SwiftSignalKit` |
| Display | `//submodules/Display:Display` |
| AccountContext | `//submodules/AccountContext:AccountContext` |
| TelegramPresentationData | `//submodules/TelegramPresentationData:TelegramPresentationData` |
| QrCode | `//submodules/QrCode:QrCode` |

Foundation and UIKit are system frameworks. All listed Bazel dependencies are already present in the actual 13.2 `submodules/SettingsUI/BUILD`; **no additional BUILD dependency is needed**.

## Native API owners checked in 13.2

- `Display/Source/ActionSheetController.swift`: `init(theme:)`, `setItemGroups`, `updateItem`, `dismissAnimated`.
- `TelegramPresentationData/Sources/ComponentsThemes.swift`: `ActionSheetControllerTheme(presentationData:)`.
- `Display/Source/ActionSheetCheckboxItem.swift`: exclusive selection implemented with two existing checkbox rows, labelled `GRAM / TON` and `USDT / TON`.
- `Display/Source/ActionSheetTextItem.swift`: native title/description and unlimited multiline plain-text address (`parseMarkdown: false`).
- `Display/Source/ActionSheetButtonItem.swift`: native accent Copy action and Close action. Copy uses `UIPasteboard.general.string`, then updates the button to the RU/EN copied confirmation.
- `QrCode/Sources/QrCode.swift`: actual native `qrCode(string:color:backgroundColor:icon:ecl:)` generation through Core Image, rendered using `Display.TransformImageNode` and `TransformImageArguments`. The small QR item adds a white plate and quiet margin. A thin address wrapper measures the existing native text item without a remaining-height cap, so the full address remains available in the scrolling group on short screens. It uses no embedded bitmap, logo cutout, URL prefix, amount, or transaction parameters.
- `Display/Source/ActionSheetItemNode.swift`: public subclass layout contract (`updateLayout`, `updateInternalLayout`).

## Recipient and behavior

The single address constant is exactly:

```text
UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo
```

It is used directly by the visible address, QR input, and clipboard write. Both owner-provided currency choices use **TON** and the same recipient, so changing the selected currency deliberately preserves the QR and address. No prototype TRC-20 option is included. The sheet performs no requests, balance lookup, signing, or transaction submission. There are no fixed amounts or payment entitlements.

The Telegram presentation language selects Russian for `ru` locales and English otherwise. Theme and font size are read from Telegram's current presentation data when the sheet opens. Copy follows Telegram's native action accent (blue in the default theme).

## Verification and remaining device checks

The Swift signatures and direct dependency edges above were checked against the actual 13.2 source. A focused host check verified that the one Swift address literal equals both `donation-requisites.json` options, is 48 ASCII characters, decodes to a 36-byte TON friendly address, and passes CRC16-XMODEM. This verifies recipient consistency, not Swift compilation or QR rendering.

No macOS/Xcode/iOS simulator is available in this environment; the payload has **not been compiled or visually verified**. Before release, run the supported full build with SettingsUI's `-warnings-as-errors`, open the support sheet in RU/EN and light/dark themes, select both options, scan the generated QR and compare its decoded value with the exact address above, paste after Copy, and check dismissal plus scrolling on small screens and large text sizes. Follow source `AGENTS.md` recording/frame requirements for the sheet's opening/closing animations.
