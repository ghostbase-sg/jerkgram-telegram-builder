import Foundation
import SwiftSignalKit

/// Main-thread account preference. Only an enabled style reads the child keys.
/// A nil style restores the native presentation without resetting the children.
public final class JerkgramGlassPreference {
    public enum Option: String, CaseIterable {
        case avatar = "Avatar"
        case tint = "Tint"
        case reduced = "Reduced"
        case settings = "Settings.Translucency"

        fileprivate var key: String {
            return self == .settings ? self.rawValue : "ProfileBlur." + self.rawValue
        }
    }

    public struct Style: Equatable {
        public let avatar: Bool
        public let tint: Bool
        public let reduced: Bool
    }

    public struct Selection: Equatable {
        fileprivate let style: Style
        fileprivate let settings: Bool

        public subscript(_ option: Option) -> Bool {
            switch option {
            case .avatar: return self.style.avatar
            case .tint: return self.style.tint
            case .reduced: return self.style.reduced
            case .settings: return self.settings
            }
        }
    }

    private let defaults: UserDefaults
    private let prefix: String
    private let published: ValuePromise<Selection?>
    private var style: Selection?
    public var current: Bool { self.style != nil }

    public init(accountPeerId: Int64, defaults: UserDefaults = .standard) {
        let prefix = "jerkgram.account.\(accountPeerId).setting.jerkgram."
        self.defaults = defaults
        self.prefix = prefix
        let value = Self.read(defaults, prefix: prefix)
        self.style = value
        self.published = ValuePromise<Selection?>(value, ignoreRepeated: true)
    }

    private static func read(_ defaults: UserDefaults, prefix: String) -> Selection? {
        guard defaults.object(forKey: prefix + "Glass.Enabled") as? Bool == true else { return nil }
        func readOption(_ option: Option) -> Bool {
            return defaults.object(forKey: prefix + option.key) as? Bool ?? false
        }
        let style = Style(avatar: readOption(.avatar), tint: readOption(.tint), reduced: readOption(.reduced))
        return Selection(style: style, settings: readOption(.settings))
    }

    public var selections: Signal<Selection?, NoError> { self.published.get() }

    public var styles: Signal<Style?, NoError> {
        return self.selections |> map { $0?.style } |> distinctUntilChanged
    }

    public var settingsStyles: Signal<Style?, NoError> {
        return self.selections |> map { $0?.settings == true ? $0?.style : nil } |> distinctUntilChanged
    }

    // The playlist uses only the master switch.
    public var changes: Signal<Bool, NoError> {
        return self.selections |> map { $0 != nil } |> distinctUntilChanged
    }

    public func setEnabled(_ value: Bool) {
        precondition(Thread.isMainThread)
        let key = self.prefix + "Glass.Enabled"
        if self.defaults.object(forKey: key) as? Bool != value {
            self.defaults.set(value, forKey: key)
        }
        self.refresh()
    }

    public func set(_ option: Option, enabled: Bool) {
        precondition(Thread.isMainThread)
        // A disappearing row can still deliver its callback after master OFF.
        guard self.current else { return }
        let key = self.prefix + option.key
        if self.defaults.object(forKey: key) as? Bool != enabled {
            self.defaults.set(enabled, forKey: key)
        }
        self.refresh()
    }

    public func refresh() {
        precondition(Thread.isMainThread)
        let next = Self.read(self.defaults, prefix: self.prefix)
        guard next != self.style else { return }
        self.style = next
        self.published.set(next)
    }
}
