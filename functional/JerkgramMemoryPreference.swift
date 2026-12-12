import Foundation
import SwiftSignalKit

/// App-scoped like the process being measured. Writes originate from the native row on main.
public final class JerkgramMemoryPreference {
    public static let shared = JerkgramMemoryPreference(defaults: .standard)
    static let key = "jerkgram.Appearance.ShowRamUnderClock"
    private let defaults: UserDefaults
    private let enabled: ValuePromise<Bool>

    init(defaults: UserDefaults) {
        self.defaults = defaults
        self.enabled = ValuePromise(defaults.object(forKey: Self.key) as? Bool ?? false, ignoreRepeated: true)
    }

    public var changes: Signal<Bool, NoError> {
        return self.enabled.get()
    }

    func setEnabled(_ value: Bool) {
        precondition(Thread.isMainThread)
        guard (self.defaults.object(forKey: Self.key) as? Bool ?? false) != value else {
            return
        }
        self.defaults.set(value, forKey: Self.key)
        self.enabled.set(value)
    }

    static func title(language: String) -> String {
        let base = language.lowercased().prefix { $0 != "-" && $0 != "_" }
        return base == "ru" ? "Память приложения под часами" : "App memory under clock"
    }
}
