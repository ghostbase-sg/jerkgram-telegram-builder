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
var closed = WinterSettings()
closed.areas = []
check(WinterSettings.read(from: defaults) == closed, "corrupt areas closed")
defaults.set(Data("future".utf8), forKey: "jerkgram.seasonalEffects.v2")
let store = WinterPreferences.shared
var values: [WinterSettings] = []
let disposable = store.changes.start(next: { values.append($0) })
waitUntil { values.count == 1 }
check(values[0] == closed, "cold bootstrap")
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
check(levelTitle(.normal, JerkgramStrings(baseLanguageCode: "ru-RU").languageCode == "ru") == "Средняя", "ru")
check(WinterSettings.Intensity.allCases.map { levelTitle($0, false) } == ["Low", "Medium", "High"], "en")
print("settings, persistence, SwiftSignalKit:", checks)

let host = ASDisplayNode()
let wallpaper = ASDisplayNode()
host.addSubnode(wallpaper)
let snow = WallpaperSnowBinding(settings: store.changes |> map { $0.snowMultiplier } |> distinctUntilChanged)
let portrait = CGSize(width: 393, height: 852)
let landscape = CGSize(width: 852, height: 393)
func current() -> CAEmitterLayer? {
    return host.nodes.last?.layer.emitters.first as? CAEmitterLayer
}
var info = ""
let diagnostic = WinterSnowDiagnostics.report.start(next: { info = $0 })
WinterSnowDiagnostics.sampleChat(window: true, chat: false, wallpaper: true, focus: true)
check(info.contains("window true · chatAS false · wallpaperAS true"), "visible custom view without AS callback")
snow.layout(host, size: .zero)
store.update(.snow(true))
check(current() == nil, "zero size")
snow.layout(host, size: portrait)
let initial = current()!
check(host.nodes.count == 2 && !host.nodes[1].isUserInteractionEnabled, "wallpaper child")
check(host.nodes[1].layer.masksToBounds && !initial.masksToBounds, "clip on host")
check(initial.emitterSize == CGSize(width: 589.5, height: 852), "SGNY field")
check(initial.emitterPosition == CGPoint(x: 0, y: -106.5), "SGNY origin")
check(initial.emitterCells?.first?.birthRate == 5, "light")
snow.layout(host, size: landscape)
check(current() === initial && initial.frame.size == landscape, "rotation no reset")
store.update(.intensity(.normal))
check(initial.superlayer == nil && initial.emitterCells == nil, "retired immediately")
check(current()?.emitterCells?.first?.birthRate == 10, "normal")
store.update(.intensity(.high))
check(current()?.emitterCells?.first?.birthRate == 15, "heavy")
UIAccessibility.isReduceMotionEnabled = true
NotificationCenter.default.post(name: UIAccessibility.reduceMotionStatusDidChangeNotification, object: nil)
check(current()?.emitterCells?.first?.birthRate == 5, "motion reduced, still visible")
for mult: Float in [0.5, 1, 1.5] {
    for power in [true, false] {
        for motion in [true, false] {
            check(WallpaperNYNode.rate(multiplier: mult, lowPower: power, reduceMotion: motion) == 10 * mult / (power || motion ? 3 : 1), "SGNY rate")
        }
    }
}
UIAccessibility.isReduceMotionEnabled = false
snow.exit()
snow.layout(host, size: portrait)
check(current() == nil && host.nodes.count == 1, "offscreen layout")
snow.enter(host)
check(current()?.emitterCells?.first?.birthRate == 15, "reenter")
store.update(.snow(false))
check(current() == nil && host.nodes.count == 1, "off")
UIImage.available = false
store.update(.snow(true))
check(current() == nil && info.contains("ERROR UIImage"), "missing texture visible in diagnostics")
UIImage.available = true
snow.layout(host, size: portrait)
check(current() != nil, "retry after texture error")
waitUntil { info.contains("visibleChain true") }
for _ in 0..<20 {
    let emitter = current()
    snow.layout(host, size: portrait)
    check(current() === emitter && host.nodes.count == 2, "one layer")
    store.update(.snow(false))
    check(host.nodes.count == 1 && emitter?.superlayer == nil, "no residual")
    store.update(.snow(true))
}
snow.layout(host, size: .zero)
check(host.nodes.count == 1, "zero teardown")
snow.exit()
diagnostic.dispose()
print("PASS wallpaper node lifecycle doubles:", checks)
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
    var recovered = text == "null" ? closed : normal
    if text.contains("future") { recovered.snow = true; recovered.profileDecoration = true }
    check(trace.last == recovered && defaults.data(forKey: WinterSettings.key) == Data(text.utf8), "invalid v1 read only")
}
defaults.set("wrong type", forKey: WinterSettings.key)
check(WinterSettings.read(from: defaults) == closed, "wrong defaults type")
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
