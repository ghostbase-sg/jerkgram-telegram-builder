import Foundation

@main
struct DocumentExportLifetimeHost {
    static func main() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        for mode in ["success", "cancel", "no-result", "repeat"] {
            let source = root.appendingPathComponent("\(mode).json")
            let output = root.appendingPathComponent("\(mode)-copy.json")
            let bytes = Data("{\"settings\":{}}".utf8)
            try bytes.write(to: source)
            var releases = 0
            var outcomes: [[URL]] = []
            var lifetime: DocumentExportLifetime? = DocumentExportLifetime(releaseSource: {
                releases += 1
                try! FileManager.default.removeItem(at: source)
            }, receiveResult: { outcomes.append($0) })
            // No result or destruction yet (e.g. before the provider appears,
            // or between a UI disappearance and the real delegate result).
            let staged = try Data(contentsOf: source)
            precondition(staged == bytes && releases == 0)
            if mode == "success" || mode == "repeat" {
                try FileManager.default.copyItem(at: source, to: output)
                lifetime?.finish([output])
                lifetime?.finish([])
                precondition(outcomes == [[output]])
            } else if mode == "cancel" {
                lifetime?.finish([])
                lifetime?.finish([])
                precondition(outcomes == [[]])
            }
            precondition(releases == 0 && FileManager.default.fileExists(atPath: source.path))
            lifetime = nil
            precondition(releases == 1 && !FileManager.default.fileExists(atPath: source.path))
            if mode == "success" || mode == "repeat" {
                let result = try Data(contentsOf: output)
                precondition(result == bytes)
            }
            if mode == "no-result" { precondition(outcomes.isEmpty) }
            print("PASS \(mode) — exact source lease, once-only outcome and saved copy")
        }
    }
}
