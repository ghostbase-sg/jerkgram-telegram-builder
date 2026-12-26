import Foundation
import SwiftSignalKit

/// The process footprint is shared, but visibility belongs to each account.
public protocol MemoryDisplayProviding: AnyObject {
    var memoryDisplayPreference: MemoryDisplayPreference { get }
}

public final class MemoryDisplayPreference {
    private let key: String
    private let defaults: UserDefaults
    private let enabled: ValuePromise<Bool>

    public init(accountId: Int64, defaults: UserDefaults = .standard) {
        let key = "DebugSettings.RAMUnderClock.\(accountId)"
        self.key = key
        self.defaults = defaults
        self.enabled = ValuePromise(defaults.bool(forKey: key), ignoreRepeated: true)
    }

    public var changes: Signal<Bool, NoError> {
        return self.enabled.get()
    }

    func setEnabled(_ value: Bool) {
        precondition(Thread.isMainThread)
        if self.defaults.bool(forKey: self.key) != value {
            self.defaults.set(value, forKey: self.key)
        }
        self.refresh()
    }

    public func refresh() {
        precondition(Thread.isMainThread)
        self.enabled.set(self.defaults.bool(forKey: self.key))
    }
}
