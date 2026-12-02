import Foundation

public struct JerkgramVisualAmount: Codable, Equatable {
    public let whole: Int64
    public let nanos: Int32

    public static func parse(_ text: String) -> Self? {
        let normalized = text.replacingOccurrences(of: " ", with: "").replacingOccurrences(of: "\u{00a0}", with: "")
            .replacingOccurrences(of: ",", with: ".")
        guard !normalized.isEmpty, normalized.utf8.count <= 29, !normalized.hasSuffix("."),
              normalized.utf8.allSatisfy({ $0 == 46 || (48 ... 57).contains($0) }) else { return nil }
        let parts = normalized.split(separator: ".", omittingEmptySubsequences: false)
        guard parts.count <= 2, let whole = Int64(parts[0].isEmpty ? "0" : String(parts[0])) else { return nil }
        let fractional = parts.count == 2 ? String(parts[1].prefix(9)) : ""
        let nanos = Int32(fractional + String(repeating: "0", count: 9 - fractional.count)) ?? 0
        return Self(whole: whole, nanos: nanos)
    }

    public var gramNanos: Int64? {
        let (scaled, scaleOverflow) = self.whole.multipliedReportingOverflow(by: 1_000_000_000)
        let (total, totalOverflow) = scaled.addingReportingOverflow(Int64(self.nanos))
        return scaleOverflow || totalOverflow ? nil : total
    }

    public var canonical: String {
        guard self.nanos > 0 else { return String(self.whole) }
        var fraction = String(format: "%09d", self.nanos)
        while fraction.last == "0" { fraction.removeLast() }
        return "\(self.whole).\(fraction)"
    }
}

public enum JerkgramTranslationRoute: Equatable {
    case native, enhancedCloud, local, unavailable

    public static func choose(master: Bool, enhanced: Bool, onDevice: Bool, localHost: Bool, source: String?) -> Self {
        guard master, enhanced else { return .native }
        guard onDevice else { return .enhancedCloud }
        guard localHost, let source, !source.isEmpty, source != "und", source != "auto" else { return .unavailable }
        return .local
    }
}

// Pure policy is shared by presentation, both reorder surfaces and transaction cleanup.
public enum JerkgramFolderOrder {
    static let maximumStoredIDs = 256

    public static func startupReady(enabled: Bool, premium: Bool?, localRead: Bool) -> Bool {
        return localRead && (!enabled || premium != nil)
    }
    public static func bounded(_ ids: [Int32]) -> [Int32] {
        var result: [Int32] = []
        var seen = Set<Int32>()
        for id in ids.prefix(self.maximumStoredIDs) where id >= 0 {
            if seen.insert(id).inserted { result.append(id) }
        }
        if !seen.contains(0) {
            if result.count == self.maximumStoredIDs { result.removeLast() }
            result.append(0)
        }
        return result
    }
    public static func effective(native: [Int32], saved: [Int32], allowed: Set<Int32>, active: Bool) -> [Int32] {
        guard active else { return native }
        let movable = [Int32(0)] + native.filter { $0 != 0 && allowed.contains($0) }
        let movableSet = Set(movable)
        var result = bounded(saved).filter { movableSet.contains($0) }
        for id in movable where !result.contains(id) { result.append(id) }
        if let first = saved.first, !movableSet.contains(first) {
            result.removeAll(where: { $0 == 0 }); result.insert(0, at: 0)
        }
        // Locked folders retain their native suffix, so ordinal-based native gates stay valid.
        result.append(contentsOf: native.filter { $0 != 0 && !allowed.contains($0) })
        return result
    }
    public static func server(native: [Int32], accepted: [Int32]) -> [Int32] {
        var result = accepted.filter { native.contains($0) }
        for id in native where !result.contains(id) { result.append(id) }
        if native.contains(0) { result.removeAll(where: { $0 == 0 }); result.insert(0, at: 0) }
        return result
    }
    public static func pruned(saved: [Int32], old: [Int32], new: [Int32]) -> [Int32] {
        let removed = Set(old).subtracting(new)
        var result = bounded(saved).filter { !removed.contains($0) }
        if let first = saved.first, first != 0, removed.contains(first) {
            result.removeAll(where: { $0 == 0 }); result.insert(0, at: 0)
        }
        return result
    }
    public static func proposalIsCurrent(enabled: Bool, premium: Bool?, generation: UInt64, proposedGeneration: UInt64) -> Bool {
        return enabled && premium == false && generation == proposedGeneration
    }
}
