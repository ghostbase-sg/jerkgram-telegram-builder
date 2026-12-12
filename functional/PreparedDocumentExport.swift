import Foundation

/// A single, already admitted local file for UIDocumentPicker's copy-out mode.
/// The caller supplies a fresh, private scratch directory and its disposal action.
/// Files may still be reading after dismissal or a delegate callback.
public final class PreparedDocumentExport {
    let url: URL
    private let releaseDirectory: () -> Void

    public init?(directory: URL, fileExtension: String, expectedSize: Int64, releaseDirectory: @escaping () -> Void, write: (URL) -> Bool, suggestedName: (URL) -> String?) {
        var transferred = false
        defer {
            if !transferred {
                releaseDirectory()
            }
        }
        let manager = FileManager.default
        guard directory.isFileURL, expectedSize > 0,
              let attributes = try? manager.attributesOfItem(atPath: directory.path),
              attributes[.type] as? FileAttributeType == .typeDirectory else {
            return nil
        }

        // Never unlink/overwrite a cache sibling or let the metadata pick a path.
        let ext = Self.validComponent(fileExtension) && fileExtension.utf8.count <= 240 ? fileExtension : "mp3"
        var staged = directory.appendingPathComponent("audio." + ext, isDirectory: false)
        guard !manager.fileExists(atPath: staged.path),
              write(staged), Self.regularFileSize(staged) == expectedSize else {
            return nil
        }
        if let name = suggestedName(staged), Self.validComponent(name) {
            let filename = name + "." + ext
            if filename.utf8.count <= 255 && filename != staged.lastPathComponent {
                let target = directory.appendingPathComponent(filename, isDirectory: false)
                if (try? manager.moveItem(at: staged, to: target)) != nil {
                    staged = target
                }
            }
        }
        self.url = staged
        self.releaseDirectory = releaseDirectory
        transferred = true
    }

    private static func regularFileSize(_ url: URL) -> Int64? {
        guard let attributes = try? FileManager.default.attributesOfItem(atPath: url.path),
              attributes[.type] as? FileAttributeType == .typeRegular else {
            return nil
        }
        return (attributes[.size] as? NSNumber)?.int64Value
    }

    private static func validComponent(_ value: String) -> Bool {
        return !value.isEmpty && !value.hasPrefix(".") && !value.contains("/") && !value.contains("\\") && !value.contains("\0")
    }

    deinit {
        self.releaseDirectory()
    }
}
