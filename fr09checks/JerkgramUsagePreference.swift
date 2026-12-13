import Foundation
import SwiftSignalKit

/// Only the local, application-wide About choice. A legacy preference does
/// not constitute authorization to collect data or start a transport.
final class JerkgramUsagePreference {
    static let shared = JerkgramUsagePreference(defaults: .standard)
    private static let key = "jerkgram.telemetry.anonymous.enabled"
    private let defaults: UserDefaults
    private let value: ValuePromise<Bool>

    init(defaults: UserDefaults) {
        self.defaults = defaults
        self.value = ValuePromise(defaults.object(forKey: Self.key) as? Bool ?? false, ignoreRepeated: true)
    }

    var current: Bool { self.defaults.object(forKey: Self.key) as? Bool ?? false }

    func refresh() {
        precondition(Thread.isMainThread)
        self.value.set(self.current)
    }

    var changes: Signal<Bool, NoError> {
        // Read back before the first row is constructed, including when a
        // different About page has just revoked a previously stored choice.
        self.refresh()
        return self.value.get()
    }

    func set(_ enabled: Bool) {
        precondition(Thread.isMainThread)
        if self.defaults.object(forKey: Self.key) as? Bool != enabled {
            self.defaults.set(enabled, forKey: Self.key)
        }
        self.refresh()
    }
}
