import Foundation
import SwiftSignalKit

/// Main-thread account preference. Never publish an account's choice into
/// the shared compatibility key (another account may be on screen).
public final class JerkgramGlassPreference {
    private let defaults: UserDefaults
    private let key: String
    private let enabled: ValuePromise<Bool>
    public private(set) var current: Bool

    public init(accountPeerId: Int64, defaults: UserDefaults = .standard) {
        let key = "jerkgram.account.\(accountPeerId).setting.jerkgram.Glass.Enabled"
        self.defaults = defaults
        self.key = key
        let value = Self.read(defaults, key: key)
        self.current = value
        self.enabled = ValuePromise(value, ignoreRepeated: true)
    }

    private static func read(_ defaults: UserDefaults, key: String) -> Bool {
        if let value = defaults.object(forKey: key) as? Bool {
            return value
        }
        guard defaults.object(forKey: "jerkgram.Settings.ActiveProjectionAccount.V176") == nil else {
            return true
        }
        return defaults.object(forKey: "jerkgram.Glass.Enabled") as? Bool ?? true
    }

    public var changes: Signal<Bool, NoError> {
        return self.enabled.get()
    }

    public func setEnabled(_ value: Bool) {
        precondition(Thread.isMainThread)
        if defaults.object(forKey: key) as? Bool != value {
            defaults.set(value, forKey: key)
        }
        self.refresh()
    }

    public func refresh() {
        precondition(Thread.isMainThread)
        self.current = Self.read(defaults, key: key)
        self.enabled.set(self.current)
    }
}
