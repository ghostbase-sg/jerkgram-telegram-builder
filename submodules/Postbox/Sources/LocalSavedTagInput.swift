import Foundation

enum LocalSavedTagInput {
    static func normalizedName(_ value: String) -> String? {
        let name = value.trimmingCharacters(in: .whitespacesAndNewlines).precomposedStringWithCanonicalMapping
        guard !name.isEmpty, name.count <= 64, name.utf8.count <= 256,
              !name.unicodeScalars.contains(where: { $0.properties.generalCategory == .control }),
              name.unicodeScalars.contains(where: { $0.properties.generalCategory != .format && !CharacterSet.whitespacesAndNewlines.contains($0) }) else { return nil }
        return name
    }

    static func identifier(_ value: String) -> UUID? {
        guard value.utf8.count == 36, let id = UUID(uuidString: value), id.uuidString.lowercased() == value else { return nil }
        return id
    }
}
