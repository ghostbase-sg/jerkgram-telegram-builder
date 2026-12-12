// Separate module, public SettingsUI API only. Same snapshots and chat chain as the 1R review.
import Foundation
import SettingsUI
import SwiftSignalKit

precondition(ProcessInfo.processInfo.environment["WINTER_ISOLATED_TEST"] == "1")
func decode(_ text: String) throws -> WinterSettings {
    try JSONDecoder().decode(WinterSettings.self, from: Data(text.utf8))
}
precondition((try? decode("{}")) == nil)
let x = try decode(#"{"snow":true,"flight":false,"profileDecoration":false,"intensity":"high"}"#)
let y = try decode(#"{"snow":false,"flight":true,"profileDecoration":true,"intensity":"normal"}"#)
let key = "jerkgram.seasonalEffects.v1"
let defaults = UserDefaults.standard
func disk() -> WinterSettings? {
    guard let data = defaults.data(forKey: key) else { return nil }
    return try? JSONDecoder().decode(WinterSettings.self, from: data)
}
func until(_ condition: () -> Bool) {
    let end = Date().addingTimeInterval(5)
    while !condition() && Date() < end {
        RunLoop.main.run(until: Date().addingTimeInterval(0.005))
    }
    precondition(condition())
}

let mode = CommandLine.arguments[1]
if mode != "reopen" { defaults.removeObject(forKey: key) }
let s = WinterPreferences.shared
if mode == "reopen" {
    var seen: [WinterSettings] = []
    let observer = s.changes.start(next: { seen.append($0) })
    until { !seen.isEmpty }
    precondition(seen == [y] && disk() == y)
    observer.dispose()
    print("PASS R1 public restart")
    exit(0)
}

var first = [Float](), second = [Float](), late = [Float]()
func listenA() -> Disposable {
    return s.changes.start(next: { v in
        first.append(v.snowMultiplier)
        if v == x { s.restore(y) }
    })
}
func listenB() -> Disposable {
    if mode == "early" {
        return s.changes.start(next: { second.append($0.snowMultiplier) })
    }
    return (s.changes |> map { $0.snowMultiplier } |> distinctUntilChanged |> deliverOnMainQueue)
        .start(next: { second.append($0) })
}
if mode != "early" {
    var ready = false
    let bootstrap = s.changes.start(next: { _ in ready = true })
    until { ready }
    bootstrap.dispose()
}
let a = mode == "reverse" ? listenB() : listenA()
let b = mode == "reverse" ? listenA() : listenB()
s.restore(x)
let expected: [Float] = mode == "early" ? [1.5, 0] : [0, 1.5, 0]
precondition(first == expected && second == expected)
until { disk() == y }
s.restore(y)
let c = s.changes.start(next: { late.append($0.snowMultiplier) })
precondition(first == expected && second == expected && late == [0] && disk() == y)
precondition(defaults.synchronize())
print("PASS R1 public", mode, "A", first, "B", second, "late", late, "disk==y", disk() == y)
a.dispose()
b.dispose()
c.dispose()
