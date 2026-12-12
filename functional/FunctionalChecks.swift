import Foundation
import SwiftSignalKit

@main
struct FunctionalChecks {
    static func waitForResult(_ ready: () -> Bool) {
        let deadline = Date().addingTimeInterval(5)
        while !ready() && Date() < deadline {
            RunLoop.main.run(until: Date().addingTimeInterval(0.01))
        }
        precondition(ready())
    }

    static func checkIcons() {
        var installed: String?
        var requests: [String?] = []
        var reply: ((Bool) -> Void)?
        var selected: [String?] = []
        var icons: AppIconSelection? = AppIconSelection(defaultName: "Default", read: { installed }, request: { choice, completion in
            requests.append(choice)
            reply = completion
        })
        weak var owner = icons
        let observation = icons!.changes.start(next: {
            precondition(Thread.isMainThread)
            selected.append($0)
        })
        icons!.select(nil)
        icons!.select("One")
        icons!.select("One")
        precondition(requests == ["One"] && selected == ["Default"])
        reply!(false)
        icons!.select("Two")
        installed = "Two"
        let backgroundReply = reply!
        DispatchQueue.global().async { backgroundReply(true) }
        waitForResult { selected == ["Default", "Two"] }
        icons!.select(nil)
        installed = nil
        reply!(true)
        installed = "External"
        icons!.refresh()
        icons!.refresh()
        precondition(requests == ["One", "Two", nil])
        precondition(selected == ["Default", "Two", "Default", "External"])
        icons!.select("One")
        icons = nil
        precondition(owner == nil)
        reply!(true)
        observation.dispose()
        print("PASS icon OS readback, failure, repeat, main delivery, reset, return and late completion")
    }

    static func checkThemeRead() throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let bytes = Data("name: Проверка".utf8)
        try bytes.write(to: url)
        defer { try? FileManager.default.removeItem(at: url) }
        var values: [Data?] = []
        let pending = MetaDisposable()
        func start(_ file: URL) {
            pending.set(readImportedThemeFile(file).start(next: { value in
                precondition(Thread.isMainThread)
                values.append(value)
            }))
        }
        start(url.appendingPathExtension("stale"))
        start(url)
        waitForResult { values.count == 1 }
        precondition(values == [bytes])
        start(url.appendingPathExtension("missing"))
        waitForResult { values.count == 2 }
        start(URL(string: "https://example.invalid/never-fetch")!)
        waitForResult { values.count == 3 }
        start(url)
        pending.dispose()
        RunLoop.main.run(until: Date().addingTimeInterval(0.1))
        precondition(values == [bytes, nil, nil])
        precondition(FileManager.default.fileExists(atPath: url.path))
        print("PASS local theme data, error, replacement, cancellation, main delivery and source preservation")
    }

    static func main() throws {
        checkIcons()
        try checkThemeRead()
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
        defaults.set(false, forKey: JerkgramMemoryPreference.key)
        preference.setEnabled(false)
        defaults.set(true, forKey: JerkgramMemoryPreference.key)
        preference.refresh()
        preference.refresh()
        defaults.removeObject(forKey: JerkgramMemoryPreference.key)
        preference.refresh()
        subscription.dispose()
        preference.setEnabled(true)
        precondition(events == [false, true, false, true, false])
        precondition(JerkgramSettingsStrings(language: "ru-RU").memory == "Память приложения под часами")
        precondition(JerkgramSettingsStrings(language: "de").memory == "App memory under clock")
        defaults.set("invalid", forKey: JerkgramMemoryPreference.key)
        let malformed = JerkgramMemoryPreference(defaults: defaults)
        var malformedValues: [Bool] = []
        let sub = malformed.changes.start(next: { malformedValues.append($0) })
        precondition(malformedValues == [false])
        sub.dispose()
        let raw = JerkgramReleaseIdentity(info: ["CFBundleShortVersionString": "13.5", "JerkgramProductDisplayVersion": "$(UNRESOLVED)"])
        precondition(raw.displayVersion == nil && raw.telegramBase == "13.5")
        let identity = JerkgramReleaseIdentity(info: ["JerkgramProductDisplayVersion": " 2.0.0 ", "CFBundleVersion": " 1 "])
        precondition(identity.displayVersion == "2.0.0" && identity.build == "1")
        precondition(JerkgramSettingsStrings(language: "RU_ru").about == "О Jerkgram")
        precondition(JerkgramSettingsStrings(language: "rug").about == "About Jerkgram")
        print("PASS locale fallback, malformed preference and separate product identity")
        print("PASS preference, restore, disposal, semantic equality, localization")

        var displayState = JerkgramMemoryDisplay()
        precondition(displayState.update(bytes: 0, time: 0) == "RAM —")
        precondition(displayState.update(bytes: 1_572_864, time: 0.5) == nil)
        precondition(displayState.update(bytes: 1_572_864, time: 1) == "RAM 2 MiB")
        precondition(displayState.update(bytes: 2_097_152, time: 2) == nil)
        precondition(displayState.update(bytes: 1_572_863, time: 3) == "RAM 1 MiB")
        precondition(displayState.update(bytes: Int.max, time: 4) != nil)
        displayState = JerkgramMemoryDisplay()
        precondition(displayState.update(bytes: 1_572_863, time: 4.1) == "RAM 1 MiB")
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
        print("PASS test-only editor echo control, marked input, UTF-16, mutation and one-shot consumption")
    }
}
