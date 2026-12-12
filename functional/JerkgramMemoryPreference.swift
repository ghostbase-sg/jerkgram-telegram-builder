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
        let current = self.defaults.object(forKey: Self.key) as? Bool ?? false
        if current != value {
            self.defaults.set(value, forKey: Self.key)
        }
        // A prior restore can already have written the requested value. Reconcile
        // the live stream even then. ValuePromise suppresses equal emissions.
        self.refresh()
    }

    func refresh() {
        precondition(Thread.isMainThread)
        self.enabled.set(self.defaults.object(forKey: Self.key) as? Bool ?? false)
    }
}
