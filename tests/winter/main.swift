import Foundation
import SwiftSignalKit

// Run only in the disposable test container with HOME=/tmp.
precondition(ProcessInfo.processInfo.environment["WINTER_ISOLATED_TEST"] == "1")
var checks = 0
func check(_ condition: @autoclosure () -> Bool, _ label: String) {
    precondition(condition(), label)
    checks += 1
}
func waitUntil(_ condition: () -> Bool) {
    let deadline = Date().addingTimeInterval(4)
    while !condition() && Date() < deadline {
        RunLoop.main.run(until: Date().addingTimeInterval(0.01))
    }
    check(condition(), "async timeout")
}

let defaults = UserDefaults.standard
// Both queue fences and the main callback are observed before checking disk.
func drain(_ owner: WinterPreferences) {
    let done = DispatchSemaphore(value: 0)
    owner.testIO {
        DispatchQueue.main.async {
            owner.testIO {
                DispatchQueue.main.async { done.signal() }
            }
        }
    }
    var signaled = false
    waitUntil {
        if !signaled { signaled = done.wait(timeout: .now()) == .success }
        return signaled
    }
}

func blockIO(_ owner: WinterPreferences) -> DispatchSemaphore {
    let entered = DispatchSemaphore(value: 0)
    let release = DispatchSemaphore(value: 0)
    owner.testIO {
        entered.signal()
        precondition(release.wait(timeout: .now() + 5) == .success)
    }
    check(entered.wait(timeout: .now() + 4) == .success, "barrier reached")
    return release
}

// Exercise internal field commands as well as a delayed read and changes to the subscriber set.
if CommandLine.arguments.contains("--r1") {
    let owner = WinterPreferences.shared
    drain(owner)
    let zero = WinterSettings()
    let x = WinterSettings(snow: true, flight: false, profileDecoration: false, intensity: .high)
    let y = WinterSettings(snow: false, flight: true, profileDecoration: true, intensity: .normal)
    var z = y
    z.apply(.snow(true))
    var last = z
    last.apply(.intensity(.low))
    owner.restore(zero)
    drain(owner)
    let gate = blockIO(owner)
    owner.refresh()
    var traces = Array(repeating: [WinterSettings](), count: 6)
    var join: Disposable?
    var removed: Disposable?
    var depth = 0
    let driver = owner.changes.start(next: { value in
        depth += 1
        precondition(depth == 1)
        traces[0].append(value)
        if value == x {
            owner.restore(y)
            join = owner.changes.start(next: { traces[3].append($0) })
            removed?.dispose()
            let cancelled = owner.changes.start(next: { traces[5].append($0) })
            cancelled.dispose()
            owner.update(.snow(true))
        } else if value == y {
            owner.update(.intensity(.low))
        }
        depth -= 1
    })
    let b = owner.changes.start(next: { traces[1].append($0) })
    let c = owner.changes.start(next: { traces[2].append($0) })
    removed = owner.changes.start(next: { traces[4].append($0) })
    owner.update(.snow(true))
    // The optimistic edit uses the current normal intensity. Trigger X with a field edit.
    owner.update(.intensity(.high))
    owner.restore(last)
    let expected = [zero, WinterSettings(snow: true), x, y, z, last]
    precondition(traces == [expected, expected, expected, [y, z, last], [zero, WinterSettings(snow: true)], []])
    let snapshot = traces
    gate.signal()
    drain(owner)
    precondition(snapshot == traces && WinterSettings.read(from: defaults) == last)
    driver.dispose()
    b.dispose()
    c.dispose()
    join?.dispose()

    // A replay can itself submit a command. Its callback must return before the next value.
    var replay: [WinterSettings] = []
    let d = owner.changes.start(next: { value in
        depth += 1
        precondition(depth == 1)
        replay.append(value)
        if value == last { owner.restore(y) }
        depth -= 1
    })
    drain(owner)
    precondition(replay == [last, y] && WinterSettings.read(from: defaults) == y)
    d.dispose()
    precondition(defaults.synchronize())
    print("PASS R1 nested commands, subscription, disposal, stale refresh and replay")
    exit(0)
}
if CommandLine.arguments.contains("--r1-reopen") {
    let expected = WinterSettings(snow: false, flight: true, profileDecoration: true, intensity: .normal)
    var seen: [WinterSettings] = []
    let observer = WinterPreferences.shared.changes.start(next: { seen.append($0) })
    drain(.shared)
    precondition(seen == [expected] && WinterSettings.read(from: defaults) == expected)
    observer.dispose()
    print("PASS R1 fenced restart")
    exit(0)
}

if CommandLine.arguments.contains("--bootstrap") {
    let owner = WinterPreferences.shared
    var snapshots: [WinterSettings] = []
    let observer = owner.changes.start(next: { snapshots.append($0) })
    owner.update(.profileDecoration(true))
    owner.update(.intensity(.low))
    drain(owner)
    let expected = WinterSettings(snow: true, flight: true, profileDecoration: true, intensity: .low)
    check(snapshots == [expected] && WinterSettings.read(from: defaults) == expected, "edit before bootstrap")
    observer.dispose()
    print("PASS third process: edits before bootstrap callback")
    exit(0)
}

if CommandLine.arguments.contains("--reopen") {
    var snapshots: [WinterSettings] = []
    let observer = WinterPreferences.shared.changes.start(next: { snapshots.append($0) })
    drain(.shared)
    let expected = WinterSettings(snow: true, flight: true, profileDecoration: false, intensity: .normal)
    check(snapshots == [expected] && WinterSettings.read(from: defaults) == expected, "cross-process cold start")
    observer.dispose()
    print("PASS second process: restored fields and subsequent edit")
    exit(0)
}

check(defaults.object(forKey: WinterSettings.key) == nil, "fresh domain")
check(WinterSettings.read(from: defaults).snowMultiplier == 0, "default off")
defaults.set(Data([0xff]), forKey: WinterSettings.key)
check(WinterSettings.read(from: defaults) == WinterSettings(), "corrupt")
defaults.set(Data("future".utf8), forKey: "jerkgram.seasonalEffects.v2")
let store = WinterPreferences.shared
var values: [WinterSettings] = []
let disposable = store.changes.start(next: { values.append($0) })
waitUntil { values.count == 1 }
check(values[0] == WinterSettings(), "cold bootstrap")
store.update(.snow(true))
store.update(.snow(true))
check(values.count == 2 && values.last?.snowMultiplier == 1, "immediate, deduplicated")
store.update(.profileDecoration(true))
store.update(.flight(true))
store.update(.intensity(.high))
check(values.last?.snowMultiplier == 1.5, "high")
store.refresh()
store.update(.snow(false))
drain(store)
check(WinterSettings.read(from: defaults) == values.last, "pending write persisted")
check(values.count == 6 && values.last?.flight == true && values.last?.profileDecoration == true, "stale refresh, independent flags")
check(defaults.data(forKey: "jerkgram.seasonalEffects.v2") == Data("future".utf8), "other version intact")
var restored = WinterSettings()
restored.apply(.snow(true))
restored.apply(.intensity(.low))
defaults.set(try JSONEncoder().encode(restored), forKey: WinterSettings.key)
store.refresh()
waitUntil { values.last == restored }
check(values.last?.snowMultiplier == 0.5, "restore")
disposable.dispose()
let count = values.count
store.update(.snow(false))
check(values.count == count, "disposed")
check(JerkgramStrings(baseLanguageCode: "ru-RU").winter == "Праздничные эффекты", "ru")
check(JerkgramStrings(baseLanguageCode: "en").snowLevels.count == WinterSettings.Intensity.allCases.count, "en")
print("settings, persistence, SwiftSignalKit:", checks)

var input = WinterSnowPolicy.Input()
var policy = WinterSnowPolicy()
input.visible = true
input.active = true
input.primary = true
check(policy.update(input) == .none, "off")
input.multiplier = 1
check(policy.update(input) == .replace(1, 10), "SGNY normal")
check(policy.rate * WinterSnowPolicy.lifetime == 550, "normal steady-state estimate")
check(policy.update(input) == .none, "idempotent")
input.lowPower = true
check(policy.update(input) == .replace(2, 10.0 / 3), "LPM replaces old cohort")
check(!policy.accepts(1) && policy.accepts(2), "stale after throttle")
input.lowPower = false
check(policy.update(input) == .replace(3, 10), "recover")
input.heat = .fair
check(policy.update(input) == .none, "fair")
for heat in [WinterSnowPolicy.Heat.serious, .critical] {
    input.heat = heat
    check(policy.update(input) == .remove, "heat")
    input.heat = .nominal
    _ = policy.update(input)
}
for i in 0 ..< 100 {
    let old = policy.generation
    switch i % 5 {
    case 0: input.visible = false
    case 1: input.active = false
    case 2: input.primary = false
    case 3: input.reducedMotion = true
    default: input.multiplier = 0
    }
    check(policy.update(input) == .remove, "revoke")
    check(!policy.accepts(old) && policy.rate == 0, "no stale install")
    check(policy.update(input) == .none, "double revoke")
    input = WinterSnowPolicy.Input(visible: true, primary: true, active: true, multiplier: 1)
    check(policy.update(input) == .replace(old + 2, 10), "resume")
    check(!policy.accepts(old) && policy.accepts(old + 2), "generation")
}
print("PASS total:", checks)

let context = AccountContext()
let shared = context.sharedContext
shared.accounts.set(Accounts(primary: context))
let parent = CALayer()
let background = CALayer()
parent.addSublayer(background)
let history = CALayer()
parent.addSublayer(history)
var host: WinterChatSnow? = WinterChatSnow(context: context)
weak var observedHost = host
let rect = CGRect(x: 0, y: 0, width: 400, height: 800)
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 50))
check(parent.emitters.isEmpty, "no layer OFF")
store.update(.intensity(.normal))
store.update(.snow(true))
store.update(.snow(false))
store.update(.snow(true))
waitUntil { parent.emitters.count == 1 }
weak var firstLayer = parent.emitters.first as? CAEmitterLayer
weak var firstTexture = firstLayer?.emitterCells?.first?.contents as? Texture
check(firstLayer?.emitterSize == CGSize(width: 600, height: 800), "field")
check(firstLayer?.emitterPosition == CGPoint(x: 0, y: -150), "clipped field")
check(firstLayer?.emitterCells?.first?.birthRate == 10 && firstTexture != nil, "normal")
let placeholder = CALayer()
parent.insertSublayer(placeholder, below: history)
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 50, left: 7, bottom: 80, right: 9))
check(parent.children.count == 4 && parent.children[0] === background && parent.children[1] === firstLayer
    && parent.children[2] === placeholder && parent.children[3] === history, "relative order around placeholder")
check(firstLayer?.frame == CGRect(x: 7, y: 50, width: 384, height: 670), "four insets")
check(firstLayer?.emitterPosition == CGPoint(x: -7, y: -150), "offset field")
placeholder.removeFromSuperlayer()
let alternate = CALayer()
alternate.addSublayer(history)
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 50))
check(parent.emitters.isEmpty && alternate.children.first === firstLayer && alternate.children.last === history, "move below history")
parent.addSublayer(history)
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 50))
check(alternate.emitters.isEmpty && parent.children[1] === firstLayer && parent.children.last === history, "return below history")
shared.power.set(true)
check(firstLayer == nil && parent.emitters.count == 1, "old emitter released")
check((parent.emitters.first as? CAEmitterLayer)?.emitterCells?.first?.birthRate == Float(10) / 3, "throttle")
shared.active.set(false)
check(parent.emitters.isEmpty && firstTexture == nil, "background releases texture")
shared.active.set(true)
waitUntil { parent.emitters.count == 1 }
let other = AccountContext()
shared.accounts.set(Accounts(primary: other))
check(parent.emitters.isEmpty, "account switch")
shared.accounts.set(Accounts(primary: context))
waitUntil { parent.emitters.count == 1 }
UIAccessibility.isReduceMotionEnabled = true
NotificationCenter.default.post(name: UIAccessibility.reduceMotionStatusDidChangeNotification, object: nil)
check(parent.emitters.isEmpty, "reduce motion notification")
UIAccessibility.isReduceMotionEnabled = false
NotificationCenter.default.post(name: UIAccessibility.reduceMotionStatusDidChangeNotification, object: nil)
waitUntil { parent.emitters.count == 1 }
store.update(.snow(false))
check(parent.emitters.isEmpty, "immediate off")
store.update(.snow(true))
waitUntil { parent.emitters.count == 1 }
history.removeFromSuperlayer()
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 50))
check(parent.emitters.isEmpty, "no parent")
parent.addSublayer(history)
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 50))
waitUntil { parent.emitters.count == 1 }
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 900))
check(parent.emitters.isEmpty, "occluded")
host?.layout(below: history, bounds: rect, insets: UIEdgeInsets(top: 50))
waitUntil { parent.emitters.count == 1 }
host = nil
check(observedHost == nil && parent.emitters.isEmpty, "unmount releases host")
shared.active.set(false)
shared.active.set(true)
RunLoop.main.run(until: Date().addingTimeInterval(0.05))
check(parent.emitters.isEmpty, "no resurrection")
print("PASS including renderer lifecycle doubles:", checks)

// The previous renderer cases finish with real writes. Drain before simulating a legacy external writer.
drain(store)
let low = WinterSettings(snow: false, flight: false, profileDecoration: true, intensity: .low)
let normal = WinterSettings()
var trace: [WinterSettings] = []
let recording = store.changes.start(next: { trace.append($0) })
store.restore(low)
drain(store)
defaults.set(try JSONEncoder().encode(normal), forKey: WinterSettings.key)
let readGate = blockIO(store)
store.refresh()
store.update(.flight(true))
check(WinterSettings.read(from: defaults) == normal, "no write over external restore")
readGate.signal()
drain(store)
let expected = WinterSettings(snow: false, flight: true, profileDecoration: false, intensity: .normal)
check(trace.last == expected && WinterSettings.read(from: defaults) == expected, "W1-06 exact regression")

// Two overlapping reads and an edit equal to the old value must not lose intent.
defaults.set(try JSONEncoder().encode(low), forKey: WinterSettings.key)
store.refresh()
store.update(.flight(true))
store.refresh()
store.update(.snow(true))
store.update(.intensity(.high))
drain(store)
let merged = WinterSettings(snow: true, flight: true, profileDecoration: true, intensity: .high)
check(trace.last == merged && WinterSettings.read(from: defaults) == merged, "merge repeated refresh")
let writeGate = blockIO(store)
store.update(.intensity(.low))
store.refresh()
store.update(.profileDecoration(false))
store.restore(normal)
store.update(.flight(true))
let beforeRelease = trace
writeGate.signal()
drain(store)
check(trace == beforeRelease && trace.last == expected, "stale callback ignored")
check(WinterSettings.read(from: defaults) == expected, "restore after pending writes")

for text in ["{}", "null", #"{"snow":true,"flight":false,"profileDecoration":true,"intensity":"future"}"#] {
    defaults.set(Data(text.utf8), forKey: WinterSettings.key)
    store.refresh()
    drain(store)
    check(trace.last == normal && defaults.data(forKey: WinterSettings.key) == Data(text.utf8), "invalid v1 read only")
}
defaults.set("wrong type", forKey: WinterSettings.key)
check(WinterSettings.read(from: defaults) == normal, "wrong defaults type")
check(defaults.data(forKey: "jerkgram.seasonalEffects.v2") == Data("future".utf8), "foreign version preserved")
recording.dispose()
print("PASS W1-06 barriers, equal intent, stale reads, malformed data:", checks)
// The isolated Linux Foundation domain needs an explicit flush across processes.
// This is test-only. Production does not call synchronize or wait for I/O.
let restartGate = blockIO(store)
store.restore(low)
store.refresh()
store.restore(WinterSettings(snow: true, flight: false, profileDecoration: false, intensity: .normal))
store.update(.flight(true))
restartGate.signal()
drain(store)
check(defaults.synchronize(), "Linux harness flush")
