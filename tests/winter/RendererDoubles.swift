// Linux only. Minimal CA, UIImage and ASDisplayNode boundary doubles. No pixel simulation.
import Foundation
import SwiftSignalKit

enum UIAccessibility {
    static var isReduceMotionEnabled = false
    static let reduceMotionStatusDidChangeNotification = Notification.Name("motion")
}
extension Notification.Name {
    static let NSProcessInfoPowerStateDidChange = Notification.Name("power")
}
extension ProcessInfo {
    enum Thermal: Int { case nominal, fair, serious, critical }
    static let thermalStateDidChangeNotification = Notification.Name("heat")
    var isLowPowerModeEnabled: Bool { false }
    var thermalState: Thermal { .nominal }
}
struct UIColor {
    static let clear = UIColor()
    static let white = UIColor()
    var cgColor: Int = 0
    func withAlphaComponent(_ alpha: Double) -> Self { self }
}
class CALayer {
    var opacity: Float = 1, speed: Float = 1
    var masksToBounds = false, isHidden = false
    weak var superlayer: CALayer?
    var children: [CALayer] = []
    var emitters: [CALayer] { children.filter { $0 is CAEmitterLayer } }
    func addSublayer(_ layer: CALayer) {
        layer.removeFromSuperlayer()
        layer.superlayer = self
        children.append(layer)
    }
    func insertSublayer(_ layer: CALayer, below: CALayer) {
        precondition(below.superlayer === self && Thread.isMainThread)
        layer.removeFromSuperlayer()
        layer.superlayer = self
        children.insert(layer, at: children.firstIndex { $0 === below }!)
    }
    func removeFromSuperlayer() {
        superlayer?.children.removeAll { $0 === self }
        superlayer = nil
    }
}
final class CAEmitterLayer: CALayer {
    enum Mode { case circle, surface, oldestLast }
    var backgroundColor = 0
    var emitterShape = Mode.circle, emitterMode = Mode.surface, renderMode = Mode.oldestLast
    var emitterCells: [CAEmitterCell]?
    var frame = CGRect.zero, emitterPosition = CGPoint.zero, emitterSize = CGSize.zero
}
final class CAEmitterCell {
    var name: String?
    var contents: Any?
    var scale: CGFloat = 0, scaleRange: CGFloat = 0, velocity: CGFloat = 0, velocityRange: CGFloat = 0
    var xAcceleration: CGFloat = 0, yAcceleration: CGFloat = 0, emissionRange: CGFloat = 0
    var spin: CGFloat = 0, spinRange: CGFloat = 0
    var birthRate: Float = 0, lifetime: Float = 0
    var color = 0
}
enum CATransaction {
    static func begin() {}
    static func setDisableActions(_ value: Bool) {}
    static func commit() {}
}
final class Texture { let width = 128, height = 128 }
final class UIImage {
    static var available = true
    let cgImage: Texture? = Texture()
    init?(bundleImageName: String) {
        precondition(bundleImageName == "SGSnowflake")
        if !UIImage.available { return nil }
    }
}
class ASDisplayNode {
    var frame = CGRect.zero
    var bounds: CGRect { frame }
    var isUserInteractionEnabled = true
    let layer = CALayer()
    weak var supernode: ASDisplayNode?
    var nodes = [ASDisplayNode]()
    var view: ASDisplayNode { self }
    var window: ASDisplayNode? { self.supernode }
    func addSubnode(_ node: ASDisplayNode) {
        node.removeFromSupernode()
        node.supernode = self
        nodes.append(node)
        self.layer.addSublayer(node.layer)
    }
    func removeFromSupernode() {
        supernode?.nodes.removeAll { $0 === self }
        self.layer.removeFromSuperlayer()
        supernode = nil
    }
}
