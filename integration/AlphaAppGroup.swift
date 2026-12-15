import Foundation
#if canImport(Darwin)
import Darwin
#else
import Glibc
#endif

/// Compiled only in the personal Alpha. A provisioning profile suggests a
/// name. Only iOS can grant the current process access to the container.
public enum AlphaAppGroup {
    static let host = "com.jerkgram.ios.alpha"
    static let primary = "group." + host
    static let directory = "JerkgramAlpha"

    static func allowed(_ name: String) -> Bool {
        let stable = String(primary.dropLast(".alpha".count))
        guard name.hasPrefix("group."), name.count > "group.".count,
              name != stable, !name.hasPrefix(stable + ".") || name.hasPrefix(primary),
              !name.hasSuffix("."), !name.contains("..") else { return false }
        return name.utf8.allSatisfy {
            (65...90).contains($0) || (97...122).contains($0) || (48...57).contains($0) || $0 == 45 || $0 == 46
        }
    }

    static func groups(_ data: Data) -> [String]? {
        // Read only the XML in the CMS envelope. Never log the profile or
        // use it as an authorization decision.
        guard let start = data.range(of: Data("<plist".utf8)),
              let end = data.range(of: Data("</plist>".utf8), in: start.upperBound..<data.endIndex),
              let plist = try? PropertyListSerialization.propertyList(
                from: data[start.lowerBound..<end.upperBound], options: [], format: nil
              ) as? [String: Any],
              let entitlements = plist["Entitlements"] as? [String: Any] else { return nil }
        return entitlements["com.apple.security.application-groups"] as? [String]
    }

    static func preferred(_ names: [String], fallback: String) -> String? {
        // Build203 priority. Never choose by profile order or by trying
        // unrelated containers until one opens.
        let candidates = Set(names.filter { !$0.isEmpty })
        if candidates.contains(fallback) { return fallback }
        let role = candidates.filter { $0.hasSuffix(".1") }
        if role.count == 1 { return role.first }
        return candidates.count == 1 ? candidates.first : nil
    }

    static func resolve(base: String, bundle: URL) -> String? {
        let fallback = "group." + base
        guard allowed(fallback) else { return nil }
        func profile(_ url: URL) -> [String]? {
            guard let data = try? Data(contentsOf: url.appendingPathComponent("embedded.mobileprovision"),
                                       options: .mappedIfSafe) else { return nil }
            return groups(data)
        }
        let own = profile(bundle)
        var selected = own.flatMap { preferred($0, fallback: fallback) }
        if bundle.pathExtension == "appex" {
            let app = bundle.deletingLastPathComponent().deletingLastPathComponent()
            guard app.pathExtension == "app" else { return nil }
            if let parent = profile(app) {
                let common = preferred(parent, fallback: fallback) ?? fallback
                guard selected == nil || selected == common else { return nil }
                selected = common
            } else if let selected, selected != fallback {
                // A host without a profile can only derive its ordinary group.
                return nil
            }
        }
        let name = selected ?? fallback
        return allowed(name) ? name : nil
    }

    public static func identifier(for base: String) -> String {
        // Empty names are rejected by PasscodeEnvironment and container().
        // Don't memoize a transient failure across a protected-data retry.
        return resolve(base: base, bundle: Bundle.main.bundleURL) ?? ""
    }

    public static func keychainScope(for name: String) -> String? {
        return name == primary ? nil : host
    }

    #if os(iOS)
    public static func authorizedContainer(_ name: String) -> URL? {
        guard allowed(name) else { return nil }
        return FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: name)
    }

    public static func container(_ name: String) -> URL? {
        guard let url = authorizedContainer(name) else { return nil }
        return storage(in: url, name: name, create: false)
    }
    #endif

    public static func storage(in url: URL, name: String, create: Bool) -> URL? {
        guard allowed(name) else { return nil }
        if name == primary { return url } // Keep existing Alpha storage in place.
        // Signers can reuse anonymous role names. Never open the unscoped
        // Telegram database, legacy settings or key files in such a group.
        let flags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC
        let parent = open(url.path, flags)
        guard parent >= 0 else { return nil }
        defer { close(parent) }
        // A pre-existing unscoped store can belong to the stable app. Do
        // not enter it, claim the container, or attempt to migrate its data.
        var existing = stat()
        guard fstatat(parent, "telegram-data", &existing, AT_SYMLINK_NOFOLLOW) != 0, errno == ENOENT else { return nil }
        if create && mkdirat(parent, directory, 0o700) != 0 && errno != EEXIST { return nil }
        let fd = openat(parent, directory, flags)
        guard fd >= 0 else { return nil }
        defer { close(fd) }
        let scoped = url.appendingPathComponent(directory, isDirectory: true)
        var opened = stat()
        var current = stat()
        guard fstat(fd, &opened) == 0, lstat(scoped.path, &current) == 0,
              current.st_dev == opened.st_dev, current.st_ino == opened.st_ino else { return nil }
        return scoped
    }
}
