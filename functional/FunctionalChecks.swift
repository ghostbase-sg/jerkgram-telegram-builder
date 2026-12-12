import Foundation
import SwiftSignalKit

@main
struct FunctionalChecks {
    static func main() {
        let suite = "jg2-tests-" + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        let preference = JerkgramMemoryPreference(defaults: defaults)
        var events: [Bool] = []
        let subscription = preference.changes.start(next: { events.append($0) })
        preference.setEnabled(false)
        preference.setEnabled(true)
        preference.setEnabled(true)
        precondition(events == [false, true])
        precondition(defaults.bool(forKey: "jerkgram.Appearance.ShowRamUnderClock"))
        let restored = JerkgramMemoryPreference(defaults: defaults)
        var restoredEvents: [Bool] = []
        let observation = restored.changes.start(next: { restoredEvents.append($0) })
        precondition(restoredEvents == [true])
        observation.dispose()
        preference.setEnabled(false)
        subscription.dispose()
        preference.setEnabled(true)
        precondition(events == [false, true, false])
        precondition(JerkgramMemoryPreference.title(language: "ru-RU") == "Память приложения под часами")
        precondition(JerkgramMemoryPreference.title(language: "de") == "App memory under clock")
        print("PASS preference, restore, disposal, semantic equality, localization")

        var displayState = JerkgramMemoryDisplay()
        precondition(displayState.update(bytes: 0, time: 0) == "RAM —")
        precondition(displayState.update(bytes: 1_572_864, time: 0.5) == nil)
        precondition(displayState.update(bytes: 1_572_864, time: 1) == "RAM 2 MB")
        precondition(displayState.update(bytes: 2_097_152, time: 2) == nil)
        precondition(displayState.update(bytes: 1_572_863, time: 3) == "RAM 1 MB")
        precondition(displayState.update(bytes: Int.max, time: 4) != nil)
        displayState = JerkgramMemoryDisplay()
        precondition(displayState.update(bytes: 1_572_863, time: 4.1) == "RAM 1 MB")
        print("PASS footprint missing, rounding, overflow, throttling, equal values and reactivation")

        typealias Echo = ComposerInputEcho<Int>
        let editor = NSObject(), theme = NSObject()
        let rendering = Echo.Rendering(theme: ObjectIdentifier(theme), fontSize: 17, spoilersRevealed: false, fullTranslucency: true, availableEmojis: [])
        let selection = NSRange(location: 1, length: 0)
        let display = NSMutableAttributedString(string: "é")
        var pending: Echo? = Echo(editor: editor, value: 1, selection: selection, rendering: rendering, display: display)
        let echo = Echo.take(&pending)!
        precondition(Echo.take(&pending) == nil)
        func matches(_ text: String, _ marked: Bool, _ value: Int) -> Bool {
            return echo.matches(editor: editor, value: value, selection: selection, rendering: rendering,
                                marked: marked, liveSelection: selection, liveText: display.string, display: display,
                                literal: text, liveValue: 1)
        }
        precondition(matches("é", false, 1))
        precondition(!matches("é", true, 1))
        precondition(!matches("e\u{301}", false, 1))
        precondition(!matches("é", false, 2))
        display.addAttribute(NSAttributedString.Key("test"), value: 1, range: NSRange(location: 0, length: 1))
        precondition(!matches("é", false, 1))
        print("PASS editor echo, marked input, UTF-16, mutation and one-shot consumption")
    }
}
