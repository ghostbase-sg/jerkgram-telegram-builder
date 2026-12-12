// Linux only. Minimal CA, ImageIO and Telegram boundary doubles. No pixel simulation.
import Foundation
import SwiftSignalKit

struct UIEdgeInsets { var top: CGFloat = 0, left: CGFloat = 0, bottom: CGFloat = 0, right: CGFloat = 0 }
extension CGRect {
    func inset(by value: UIEdgeInsets) -> CGRect {
        CGRect(x: minX + value.left, y: minY + value.top, width: width - value.left - value.right, height: height - value.top - value.bottom)
    }
}
enum UIAccessibility {
    static var isReduceMotionEnabled = false
    static let reduceMotionStatusDidChangeNotification = Notification.Name("motion")
}
extension Notification.Name {
    static let NSProcessInfoPowerStateDidChange = Notification.Name("power")
}
extension ProcessInfo {
    enum Thermal { case nominal, fair, serious, critical }
    static let thermalStateDidChangeNotification = Notification.Name("heat")
    var isLowPowerModeEnabled: Bool { false }
    var thermalState: Thermal { .nominal }
}
struct UIColor {
    static let white = UIColor()
    var cgColor: Int = 0
    func withAlphaComponent(_ alpha: Double) -> Self { self }
}
class CALayer {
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
    var masksToBounds = false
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
typealias CFURL = URL
typealias CFDictionary = [String: Bool]
let kCGImageSourceShouldCacheImmediately = "decode"
struct BundleDouble {
    func url(forResource: String, withExtension: String) -> URL? {
        precondition(!Thread.isMainThread)
        return URL(fileURLWithPath: "/tmp/example.png")
    }
}
func getAppBundle() -> BundleDouble { BundleDouble() }
func CGImageSourceCreateWithURL(_ url: URL, _ options: Any?) -> URL? { url }
final class Texture {}
func CGImageSourceCreateImageAtIndex(_ source: URL, _ index: Int, _ options: CFDictionary) -> Texture? {
    precondition(!Thread.isMainThread)
    return Texture()
}
func automaticEnergyUsageShouldBeOn(settings: Bool) -> Signal<Bool, NoError> { .single(settings) }
final class AccountContext {
    let sharedContext = SharedDouble()
}
final class SharedDouble {
    let accounts = ValuePromise<Accounts>()
    let active = ValuePromise<Bool>(true)
    let power = ValuePromise<Bool>(false)
    var activeAccountContexts: Signal<Accounts, NoError> { accounts.get() }
    var applicationBindings: SharedDouble { self }
    var applicationIsActive: Signal<Bool, NoError> { active.get() }
    var automaticMediaDownloadSettings: Signal<Bool, NoError> { power.get() }
}
struct Accounts: Equatable {
    weak var primary: AccountContext?
    static func ==(lhs: Self, rhs: Self) -> Bool { lhs.primary === rhs.primary }
}
