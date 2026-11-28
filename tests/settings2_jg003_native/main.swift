// Test doubles replace rendering only; production ownership/color code is extracted.
import Foundation
struct UIColor: Equatable {
    let white: Double
    let alpha: Double
    static let clear = UIColor(white: 0, alpha: 0)
}
final class Node {
    var isHidden = false
    var backgroundColor: UIColor? = nil
}
final class InfoItemNode {
    let backgroundNode = Node()
    // PRODUCTION_SETTER
}
class PeerInfoScreenItem {}
final class PeerInfoScreenInfoItem: PeerInfoScreenItem {
    let usesContainerBackground: Bool
    var ghostBaseContainerBackgroundEnabled = false
    init(_ optIn: Bool = false) { self.usesContainerBackground = optIn }
}
struct Theme {
    let overallDarkAppearance: Bool
    let list = ListTheme()
}
struct ListTheme {
    let itemBlocksBackgroundColor = UIColor(white: 0.4, alpha: 1)
    let itemBlocksSeparatorColor = UIColor(white: 0.5, alpha: 1)
}
struct PresentationData { let theme: Theme }
final class Section {
    var ghostBaseGlassEnabled = false
    var ghostBaseDarkBackgroundAlpha: Double? = nil
    let backgroundNode = Node()
    let itemContainerNode = Node()
    let topSeparatorNode = Node()
    let bottomSeparatorNode = Node()
    func update(_ item: PeerInfoScreenItem, dark: Bool) {
        let presentationData = PresentationData(theme: Theme(overallDarkAppearance: dark))
        // PRODUCTION_FILL
        // PRODUCTION_PROPAGATION
    }
}
func apply(_ item: PeerInfoScreenInfoItem, _ itemNode: InfoItemNode) {
    // PRODUCTION_GATE
}
let warning = PeerInfoScreenInfoItem(WARNING_OPT_IN)
let unrelated = PeerInfoScreenInfoItem()
let warningNode = InfoItemNode()
let unrelatedNode = InfoItemNode()
let section = Section()
for dark in [false, true] {
    // Same objects: on -> off -> on proves reset and subsequent restoration.
    for enabled in [true, false, true, false] {
        section.ghostBaseGlassEnabled = enabled
        section.update(warning, dark: dark)
        apply(warning, warningNode)
        precondition(warningNode.backgroundNode.isHidden == enabled)
        let expected = enabled ? UIColor(white: dark ? 0 : 1, alpha: dark ? 0.26 : 0.18) : Theme(overallDarkAppearance: dark).list.itemBlocksBackgroundColor
        precondition(section.backgroundNode.backgroundColor == expected)
        section.update(unrelated, dark: dark)
        apply(unrelated, unrelatedNode)
        precondition(!unrelatedNode.backgroundNode.isHidden)
    }
}
print("JG003 native ownership / light-dark / live reuse / unrelated callers: PASS")
