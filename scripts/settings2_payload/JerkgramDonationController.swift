import Foundation
import UIKit
import AsyncDisplayKit
import SwiftSignalKit
import Display
import AccountContext
import TelegramPresentationData
import QrCode

// Owner-provided public recipient. Both supported tokens use this TON address.
private let jerkgramDonationAddress = "UQArdzNSTkjUDwvAVR9xBqRRZeFL_jsWH866XDBSFCgU2zVo"

public func jerkgramDonationController(context: AccountContext) -> ViewController {
    return JerkgramDonationController(context: context)
}

private final class JerkgramDonationController: ActionSheetController {
    private let isRussian: Bool
    private var selectedCurrency = 0

    init(context: AccountContext) {
        let presentationData = context.sharedContext.currentPresentationData.with { $0 }
        self.isRussian = presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        super.init(theme: ActionSheetControllerTheme(presentationData: presentationData))

        let heading = self.isRussian ? "Поддержать Jerkgram" : "Support Jerkgram"
        let description = self.isRussian
            ? "Добровольная поддержка развития проекта. Выберите валюту в сети TON."
            : "Voluntary support for the project's development. Choose a currency on the TON network."
        self.setItemGroups([
            ActionSheetItemGroup(items: [
                ActionSheetTextItem(title: "**\(heading)**\n\n\(description)", font: .large),
                self.currencyItem(index: 0),
                self.currencyItem(index: 1),
                JerkgramDonationQrItem(),
                JerkgramDonationAddressItem(),
                self.copyItem(copied: false)
            ]),
            ActionSheetItemGroup(items: [
                ActionSheetButtonItem(title: self.isRussian ? "Закрыть" : "Close", font: .bold, action: { [weak self] in
                    self?.dismissAnimated()
                })
            ])
        ])
    }

    required init(coder aDecoder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    private func currencyItem(index: Int) -> ActionSheetItem {
        return ActionSheetCheckboxItem(
            title: index == 0 ? "GRAM" : "USDT",
            label: "TON",
            value: self.selectedCurrency == index,
            action: { [weak self] _ in
                guard let self else {
                    return
                }
                self.selectedCurrency = index
                for currencyIndex in 0 ..< 2 {
                    self.updateItem(groupIndex: 0, itemIndex: currencyIndex + 1, { _ in
                        return self.currencyItem(index: currencyIndex)
                    })
                }
                self.updateItem(groupIndex: 0, itemIndex: 5, { _ in
                    return self.copyItem(copied: false)
                })
            }
        )
    }

    private func copyItem(copied: Bool) -> ActionSheetItem {
        let title: String
        if copied {
            title = self.isRussian ? "Адрес скопирован" : "Address copied"
        } else {
            title = self.isRussian ? "Скопировать адрес" : "Copy address"
        }
        return ActionSheetButtonItem(title: title, color: .accent, font: .bold, action: { [weak self] in
            UIPasteboard.general.string = jerkgramDonationAddress
            self?.updateItem(groupIndex: 0, itemIndex: 5, { [weak self] item in
                return self?.copyItem(copied: true) ?? item
            })
        })
    }
}

// Preserve the full native multiline address even when the group needs scrolling.
// ActionSheetTextNode otherwise measures against the group's remaining height.
private final class JerkgramDonationAddressItem: ActionSheetItem {
    func node(theme: ActionSheetControllerTheme) -> ActionSheetItemNode {
        return JerkgramDonationAddressNode(theme: theme)
    }

    func updateNode(_ node: ActionSheetItemNode) {
    }
}

private final class JerkgramDonationAddressNode: ActionSheetItemNode {
    private let textNode: ActionSheetItemNode

    override init(theme: ActionSheetControllerTheme) {
        self.textNode = ActionSheetTextItem(title: jerkgramDonationAddress, font: .large, parseMarkdown: false).node(theme: theme)
        super.init(theme: theme)
        self.addSubnode(self.textNode)
    }

    override func updateLayout(constrainedSize: CGSize, transition: ContainedViewLayoutTransition) -> CGSize {
        let size = self.textNode.updateLayout(constrainedSize: CGSize(width: constrainedSize.width, height: .greatestFiniteMagnitude), transition: transition)
        self.textNode.frame = CGRect(origin: .zero, size: size)
        self.updateInternalLayout(size, constrainedSize: constrainedSize)
        return size
    }
}

// The QR content is custom; the sheet, choices, text and actions are Telegram's.
private final class JerkgramDonationQrItem: ActionSheetItem {
    func node(theme: ActionSheetControllerTheme) -> ActionSheetItemNode {
        return JerkgramDonationQrNode(theme: theme)
    }

    func updateNode(_ node: ActionSheetItemNode) {
        // This immutable item always renders the same owner-provided recipient.
    }
}

private final class JerkgramDonationQrNode: ActionSheetItemNode {
    private let plateNode = ASDisplayNode()
    private let imageNode = TransformImageNode()

    override init(theme: ActionSheetControllerTheme) {
        super.init(theme: theme)
        self.plateNode.backgroundColor = .white
        self.plateNode.isUserInteractionEnabled = false
        self.imageNode.isUserInteractionEnabled = false
        self.imageNode.isAccessibilityElement = false
        self.addSubnode(self.plateNode)
        self.plateNode.addSubnode(self.imageNode)
        self.imageNode.setSignal(qrCode(
            string: jerkgramDonationAddress,
            color: .black,
            backgroundColor: .white,
            icon: .none,
            ecl: "Q"
        ) |> map { $0.1 })
    }

    override func updateLayout(constrainedSize: CGSize, transition: ContainedViewLayoutTransition) -> CGSize {
        let side = max(1.0, min(212.0, constrainedSize.width - 32.0))
        let inset = min(16.0, side / 4.0)
        let imageSize = CGSize(width: side - inset * 2.0, height: side - inset * 2.0)
        let size = CGSize(width: constrainedSize.width, height: side + 24.0)
        self.plateNode.frame = CGRect(x: floor((size.width - side) / 2.0), y: 12.0, width: side, height: side)
        self.imageNode.asyncLayout()(TransformImageArguments(
            corners: ImageCorners(),
            imageSize: imageSize,
            boundingSize: imageSize,
            intrinsicInsets: .zero
        ))()
        self.imageNode.frame = CGRect(origin: CGPoint(x: inset, y: inset), size: imageSize)
        self.updateInternalLayout(size, constrainedSize: constrainedSize)
        return size
    }
}
