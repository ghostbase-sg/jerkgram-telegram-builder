import Foundation
import UIKit
import Display
import AsyncDisplayKit
import TelegramPresentationData
import ItemListUI

final class JerkgramAboutSettingsHeaderItem: ItemListControllerHeaderItem {
    let theme: PresentationTheme
    let strings: PresentationStrings

    init(theme: PresentationTheme, strings: PresentationStrings) {
        self.theme = theme
        self.strings = strings
    }

    func isEqual(to: ItemListControllerHeaderItem) -> Bool {
        guard let item = to as? JerkgramAboutSettingsHeaderItem else { return false }
        return self.theme === item.theme && self.strings === item.strings
    }

    func node(current: ItemListControllerHeaderItemNode?) -> ItemListControllerHeaderItemNode {
        if let current = current as? JerkgramAboutSettingsHeaderNode {
            current.update(item: self)
            return current
        }
        return JerkgramAboutSettingsHeaderNode(item: self)
    }
}

private final class JerkgramAboutSettingsHeaderNode: ItemListControllerHeaderItemNode {
    private var item: JerkgramAboutSettingsHeaderItem
    private let container = ASDisplayNode()
    private let iconNode = ASImageNode()
    private let titleNode = ImmediateTextNode()
    private let detailsNode = ImmediateTextNode()
    private var validLayout: ContainerViewLayout?
    private var contentSize = CGSize.zero
    private var contentOffset: CGFloat = 0.0
    private var navigationInset: CGFloat = 0.0

    init(item: JerkgramAboutSettingsHeaderItem) {
        self.item = item
        super.init()
        self.isUserInteractionEnabled = false
        self.iconNode.image = Self.bundledAppIcon()
        self.iconNode.contentMode = .scaleAspectFit
        self.iconNode.cornerRadius = 14.0
        self.iconNode.clipsToBounds = true
        self.iconNode.isAccessibilityElement = false
        self.titleNode.maximumNumberOfLines = 0
        self.detailsNode.maximumNumberOfLines = 0
        self.titleNode.textAlignment = .center
        self.detailsNode.textAlignment = .center
        self.titleNode.isAccessibilityElement = true
        self.titleNode.accessibilityTraits = .header
        self.detailsNode.isAccessibilityElement = true
        self.addSubnode(self.container)
        self.container.addSubnode(self.iconNode)
        self.container.addSubnode(self.titleNode)
        self.container.addSubnode(self.detailsNode)
    }

    // Read the primary app icon's actual generated names. Icon Composer builds
    // may expose no loadable PNG, so use the existing Steel Solid app icon then.
    private static func bundledAppIcon() -> UIImage? {
        if let icons = Bundle.main.object(forInfoDictionaryKey: "CFBundleIcons") as? [String: Any],
           let primary = icons["CFBundlePrimaryIcon"] as? [String: Any] {
            let names = primary["CFBundleIconFiles"] as? [String] ?? []
            for name in names.reversed() {
                if let image = UIImage(named: name, in: Bundle.main, compatibleWith: nil) {
                    return image
                }
            }
        }
        // AppDelegate's PresentationAppIcon and ThemeSettingsAppIconItem use
        // this same bundled image name; Telegram/BUILD includes its alticon PNGs.
        return UIImage(named: "JerkGramSteelSolid", in: Bundle.main, compatibleWith: nil)
    }

    func update(item: JerkgramAboutSettingsHeaderItem) {
        self.item = item
        if let layout = self.validLayout {
            let _ = self.updateLayout(layout: layout, transition: .immediate)
        }
    }

    override func updateLayout(layout: ContainerViewLayout, transition: ContainedViewLayoutTransition) -> CGFloat {
        self.validLayout = layout
        let labels = self.item.strings.jerkgram
        let details = "\(labels.jerkgramVersion): \(JerkgramReleaseIdentity.displayVersion)\n\(labels.build): \(JerkgramReleaseIdentity.build)\n\(labels.telegramBase): \(JerkgramReleaseIdentity.telegramBase)"
        // Telegram's centered header fonts; measure every line at the user's
        // current Dynamic Type size rather than clipping to a fixed-height box.
        let titleFont = UIFontMetrics(forTextStyle: .headline).scaledFont(for: Font.semibold(20.0))
        let detailsFont = UIFontMetrics(forTextStyle: .subheadline).scaledFont(for: Font.regular(15.0))
        self.titleNode.attributedText = NSAttributedString(string: "Jerkgram", font: titleFont, textColor: self.item.theme.list.itemPrimaryTextColor, paragraphAlignment: .center)
        self.detailsNode.attributedText = NSAttributedString(string: details, font: detailsFont, textColor: self.item.theme.list.freeTextColor, paragraphAlignment: .center)
        self.titleNode.accessibilityLabel = "Jerkgram"
        self.detailsNode.accessibilityLabel = details
        let left = layout.safeInsets.left + 24.0
        let width = max(1.0, layout.size.width - left - layout.safeInsets.right - 24.0)
        let centerX = left + width / 2.0
        let constrained = CGSize(width: width, height: .greatestFiniteMagnitude)
        let titleSize = self.titleNode.updateLayout(constrained)
        let detailsSize = self.detailsNode.updateLayout(constrained)
        let iconSide: CGFloat = 64.0
        self.iconNode.frame = CGRect(x: floor(centerX - iconSide / 2.0), y: 16.0, width: iconSide, height: iconSide)
        self.titleNode.frame = CGRect(x: floor(centerX - titleSize.width / 2.0), y: 92.0, width: titleSize.width, height: titleSize.height)
        let detailsY = self.titleNode.frame.maxY + 6.0
        self.detailsNode.frame = CGRect(x: floor(centerX - detailsSize.width / 2.0), y: detailsY, width: detailsSize.width, height: detailsSize.height)
        let height = max(180.0, self.detailsNode.frame.maxY + 16.0)
        self.contentSize = CGSize(width: layout.size.width, height: height)
        // ItemListUI places this header outside the scroll view and adds our
        // returned height to its navigation inset. Follow that native contract.
        self.navigationInset = (layout.navigationBarStatusBarHeight ?? 0.0) + 44.0
        self.updateContentOffset(self.contentOffset, transition: .immediate)
        // ItemListUI treats headers taller than 300 pt as including navigation.
        return height > 300.0 ? height + self.navigationInset : height
    }

    override func updateContentOffset(_ contentOffset: CGFloat, transition: ContainedViewLayoutTransition) {
        self.contentOffset = contentOffset
        self.container.frame = CGRect(origin: CGPoint(x: 0.0, y: self.navigationInset - contentOffset), size: self.contentSize)
    }
}
