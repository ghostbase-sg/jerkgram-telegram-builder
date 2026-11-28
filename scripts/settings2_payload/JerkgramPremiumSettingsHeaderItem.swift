import Foundation
import UIKit
import Display
import AsyncDisplayKit
import ItemListUI
import ComponentFlow
import TelegramPresentationData
import PremiumStarComponent

// Adapter only: the scene, star2 asset, renderer and effects remain Telegram's.
final class JerkgramPremiumSettingsHeaderItem: ItemListControllerHeaderItem {
    let theme: PresentationTheme
    let visible: Bool

    init(theme: PresentationTheme, visible: Bool) {
        self.theme = theme
        self.visible = visible
    }

    func isEqual(to: ItemListControllerHeaderItem) -> Bool {
        guard let other = to as? JerkgramPremiumSettingsHeaderItem else { return false }
        return self.theme === other.theme && self.visible == other.visible
    }

    func node(current: ItemListControllerHeaderItemNode?) -> ItemListControllerHeaderItemNode {
        if let current = current as? JerkgramPremiumSettingsHeaderNode {
            current.update(item: self)
            return current
        }
        return JerkgramPremiumSettingsHeaderNode(item: self)
    }
}

private final class JerkgramPremiumSettingsHeaderNode: ItemListControllerHeaderItemNode {
    private var star: ComponentView<Empty>?
    private var item: JerkgramPremiumSettingsHeaderItem
    private var layout: ContainerViewLayout?
    private var contentOffset: CGFloat = 0.0
    private var inHierarchy = false
    private var navigationInset: CGFloat = 0.0

    init(item: JerkgramPremiumSettingsHeaderItem) {
        self.item = item
        super.init()
        self.accessibilityElementsHidden = true
    }

    func update(item: JerkgramPremiumSettingsHeaderItem) {
        self.item = item
        self.updateStar()
    }

    override func didEnterHierarchy() {
        super.didEnterHierarchy()
        self.inHierarchy = true
        self.updateStar()
    }

    override func didExitHierarchy() {
        super.didExitHierarchy()
        self.inHierarchy = false
        self.updateStar()
    }

    private func updateStar() {
        guard let layout = self.layout else { return }
        // This version of PremiumStarComponent does not consume isVisible.
        // Release its native scene/timer when the header leaves the screen.
        guard self.item.visible && self.inHierarchy && self.contentOffset < 180.0 else {
            self.star?.view?.removeFromSuperview()
            self.star = nil
            return
        }
        let star: ComponentView<Empty>
        if let current = self.star { star = current }
        else { star = ComponentView<Empty>(); self.star = star }
        let size = star.update(
            transition: .immediate,
            component: AnyComponent(PremiumStarComponent(
                theme: self.item.theme,
                isIntro: true,
                isVisible: self.item.visible && self.inHierarchy && self.contentOffset < 180.0,
                hasIdleAnimations: false,
                backgroundColor: self.item.theme.list.blocksBackgroundColor
            )),
            environment: {},
            containerSize: CGSize(width: min(414.0, layout.size.width), height: 180.0)
        )
        if let view = star.view {
            if view.superview == nil { self.view.addSubview(view) }
            view.frame = CGRect(
                x: floor((layout.size.width - size.width) / 2.0),
                y: self.navigationInset - self.contentOffset,
                width: size.width,
                height: size.height
            )
        }
    }

    override func updateLayout(layout: ContainerViewLayout, transition: ContainedViewLayoutTransition) -> CGFloat {
        self.layout = layout
        self.navigationInset = (layout.navigationBarStatusBarHeight ?? 0.0) + 44.0
        self.updateStar()
        return 180.0
    }

    override func updateContentOffset(_ contentOffset: CGFloat, transition: ContainedViewLayoutTransition) {
        self.contentOffset = contentOffset
        self.updateStar()
    }
}
