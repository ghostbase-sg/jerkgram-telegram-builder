import Foundation

/// A chart section, its tooltip and both VoiceOver and visual legends must agree.
/// Round down to tenths, preserving the native less-than indication for tiny shares.
enum StorageUsagePresentation {
    static func percentage(_ share: Double, decimalSeparator: String) -> String {
        guard share.isFinite, share > 0 else { return "" }
        let tenths = Int(min(1.0, share) * 1000.0)
        if tenths == 0 { return "<0\(decimalSeparator)1%" }
        if tenths % 10 == 0 { return "\(tenths / 10)%" }
        return "\(tenths / 10)\(decimalSeparator)\(tenths % 10)%"
    }

    enum LegendLayout: Equatable {
        case inline
        case detailsBelow
        case separateLines
    }

    static func legendLayout(width: CGFloat, fraction: CGFloat, size: CGFloat) -> LegendLayout {
        let detailWidth = fraction + (fraction > 0 ? 4.0 : 0.0) + size
        if detailWidth > width { return .separateLines }
        return width - detailWidth - 4.0 < 96.0 ? .detailsBelow : .inline
    }

    static func progress(_ value: Float) -> Float {
        return value.isFinite ? min(1.0, max(0.0, value)) : 0.0
    }
}

/// "Other" is a presentation group, never another storage category. Sum
/// the selected bytes before dividing, so the legend and the tooltip use
/// the same numerator even for partial selection. Unselected rows still
/// show their available size. An empty selection uses Telegram's overview.
struct StorageCategoryGroup {
    private(set) var available: Int64 = 0
    private(set) var selected: Int64 = 0

    mutating func add(bytes: Int64, selected: Bool) {
        self.available += bytes
        if selected {
            self.selected += bytes
        }
    }

    func display(overview: Bool, chartBytes: Int64) -> (bytes: Int64, fraction: Double) {
        let contribution = overview ? self.available : self.selected
        let fraction = chartBytes > 0 ? Double(contribution) / Double(chartBytes) : 0.0
        return (contribution > 0 ? contribution : self.available, fraction)
    }
}

/// Main-queue lifetime of one confirmed action, including its stats refresh.
/// Engine progress may restart between stages. Only publish visible advances.
final class StorageClearProgress {
    private(set) var percent = 0
    private var refreshing = false

    func receive(_ value: Float) -> Bool {
        guard !self.refreshing else { return false }
        let next = min(99, Int(StorageUsagePresentation.progress(value) * 100))
        guard next > self.percent else { return false }
        self.percent = next
        return true
    }

    func finishEngineWork() -> Bool {
        guard !self.refreshing else { return false }
        self.refreshing = true
        self.percent = 100
        return true
    }

    // The engine reports completion, not a byte receipt. New downloads and
    // evictions can move aggregate stats in either direction during the clear.
    static func notice(russian: Bool, statsUpdated: Bool) -> String {
        if statsUpdated {
            return russian ? "Обработка запроса очистки завершена. Статистика обновлена." : "Clear request finished. Storage statistics updated."
        }
        return russian ? "Обработка запроса очистки завершена. Не удалось обновить статистику." : "Clear request finished. Storage statistics unavailable."
    }
}
