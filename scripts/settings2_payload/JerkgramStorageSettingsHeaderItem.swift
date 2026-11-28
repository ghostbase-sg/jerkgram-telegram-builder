import Foundation
import UIKit
import Display
import AsyncDisplayKit
import ItemListUI
import TelegramPresentationData
import StorageUsageScreen

final class JerkgramStorageSettingsHeaderItem: ItemListControllerHeaderItem {
    let theme: PresentationTheme
    let strings: PresentationStrings
    let measurement: JerkgramLocalStorageMeasurement

    init(theme: PresentationTheme, strings: PresentationStrings, measurement: JerkgramLocalStorageMeasurement) {
        self.theme = theme
        self.strings = strings
        self.measurement = measurement
    }

    func isEqual(to: ItemListControllerHeaderItem) -> Bool {
        guard let other = to as? JerkgramStorageSettingsHeaderItem else { return false }
        return self.theme === other.theme && self.strings === other.strings && self.measurement == other.measurement
    }

    func node(current: ItemListControllerHeaderItemNode?) -> ItemListControllerHeaderItemNode {
        if let current = current as? JerkgramStorageSettingsHeaderNode {
            current.update(item: self)
            return current
        }
        return JerkgramStorageSettingsHeaderNode(item: self)
    }
}

private final class JerkgramStorageSettingsHeaderNode: ItemListControllerHeaderItemNode {
    private let chart = JerkgramStorageChartView(frame: .zero)
    private var item: JerkgramStorageSettingsHeaderItem
    private var layout: ContainerViewLayout?
    private var contentOffset: CGFloat = 0.0
    private var navigationInset: CGFloat = 0.0

    init(item: JerkgramStorageSettingsHeaderItem) {
        self.item = item
        super.init()
        self.view.addSubview(self.chart)
    }

    func update(item: JerkgramStorageSettingsHeaderItem) {
        self.item = item
        if let layout = self.layout { let _ = self.updateLayout(layout: layout, transition: .immediate) }
    }

    override func updateLayout(layout: ContainerViewLayout, transition: ContainedViewLayoutTransition) -> CGFloat {
        self.layout = layout
        self.navigationInset = (layout.navigationBarStatusBarHeight ?? 0.0) + 44.0
        let ru = self.item.strings.baseLanguageCode.lowercased().hasPrefix("ru")
        let measurement = self.item.measurement
        let categories = [
            JerkgramStorageChartCategory(id: "media", title: ru ? "Восстановленные медиа" : "Recovered Media", bytes: measurement.recoveredMediaBytes, color: self.item.theme.list.itemAccentColor),
            JerkgramStorageChartCategory(id: "messages", title: ru ? "История сообщений" : "Message History", bytes: measurement.messageHistoryBytes, color: self.item.theme.list.itemSecondaryTextColor),
            JerkgramStorageChartCategory(id: "profiles", title: ru ? "История профилей" : "Profile History", bytes: measurement.profileHistoryBytes, color: self.item.theme.list.itemCheckColors.fillColor),
            JerkgramStorageChartCategory(id: "other", title: ru ? "Другие данные" : "Other Data", bytes: measurement.otherBytes, color: self.item.theme.list.itemPrimaryTextColor)
        ]
        let size = self.chart.update(theme: self.item.theme, strings: self.item.strings, categories: categories, width: layout.size.width)
        self.chart.frame = CGRect(x: 0.0, y: self.navigationInset - self.contentOffset, width: size.width, height: size.height)
        return size.height
    }

    override func updateContentOffset(_ contentOffset: CGFloat, transition: ContainedViewLayoutTransition) {
        self.contentOffset = contentOffset
        self.chart.frame.origin.y = self.navigationInset - contentOffset
    }
}
