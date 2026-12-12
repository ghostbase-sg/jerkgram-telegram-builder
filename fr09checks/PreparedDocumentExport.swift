import Foundation

/// A single, already admitted local file for UIDocumentPicker's copy-out mode.
/// The caller supplies a fresh, private scratch directory and its disposal action.
/// Files may still be reading after dismissal or a delegate callback.
public final class PreparedDocumentExport {
    let url: URL
    private struct StagedFile: Equatable {
        let volume: UInt64
        let number: UInt64
        let size: Int64
        let modified: Date
    }

    private struct DirectoryIdentity: Equatable {
        let volume: UInt64
        let number: UInt64

        init?(_ url: URL) {
            let host = url.host ?? ""
            guard url.isFileURL, host.isEmpty || host.lowercased() == "localhost",
                  let attributes = try? FileManager.default.attributesOfItem(atPath: url.path),
                  attributes[.type] as? FileAttributeType == .typeDirectory,
                  let volume = attributes[.systemNumber] as? NSNumber,
                  let number = attributes[.systemFileNumber] as? NSNumber else { return nil }
            self.volume = volume.uint64Value
            self.number = number.uint64Value
        }
    }

    private let directoryIdentity: DirectoryIdentity
    private let stagedFile: StagedFile
    private var handedOff = false

    var isReadyForExport: Bool {
        return !self.handedOff && DirectoryIdentity(self.url.deletingLastPathComponent()) == self.directoryIdentity
            && Self.inspect(self.url) == self.stagedFile
    }

    // One foreground presentation owns this lease. Dismissal and provider
    // callbacks do not release it early or make the staging path reusable.
    func claimForPicker() -> Bool {
        precondition(Thread.isMainThread)
        guard self.isReadyForExport else { return false }
        self.handedOff = true
        return true
    }

    private let releaseDirectory: () -> Void

    public init?(directory: URL, fileExtension: String, expectedSize: Int64, releaseDirectory: @escaping () -> Void, isCancelled: () -> Bool = { false }, write: (URL) -> Bool, suggestedName: (URL) -> String?) {
        var transferred = false
        defer {
            if !transferred {
                releaseDirectory()
            }
        }
        let manager = FileManager.default
        guard !isCancelled(), expectedSize > 0, let owner = DirectoryIdentity(directory) else {
            return nil
        }

        // Never unlink/overwrite a cache sibling or let the metadata pick a path.
        let ext = Self.validComponent(fileExtension) && fileExtension.utf8.count <= 240 ? fileExtension : "mp3"
        var staged = directory.appendingPathComponent("audio." + ext, isDirectory: false)
        guard !manager.fileExists(atPath: staged.path),
              write(staged), !isCancelled(), DirectoryIdentity(directory) == owner,
              let stagedFile = Self.inspect(staged), stagedFile.size == expectedSize else {
            return nil
        }
        let name = suggestedName(staged)
        guard !isCancelled(), DirectoryIdentity(directory) == owner, Self.inspect(staged) == stagedFile else { return nil }
        if let name, Self.validComponent(name) {
            let filename = name + "." + ext
            if filename.utf8.count <= 255 && filename != staged.lastPathComponent {
                let target = directory.appendingPathComponent(filename, isDirectory: false)
                if (try? manager.moveItem(at: staged, to: target)) != nil {
                    staged = target
                }
            }
        }
        guard !isCancelled(), DirectoryIdentity(directory) == owner, Self.inspect(staged) == stagedFile else {
            return nil
        }
        self.directoryIdentity = owner
        self.stagedFile = stagedFile
        self.url = staged
        self.releaseDirectory = releaseDirectory
        transferred = true
    }

    private static func inspect(_ url: URL) -> StagedFile? {
        guard let attributes = try? FileManager.default.attributesOfItem(atPath: url.path),
              attributes[.type] as? FileAttributeType == .typeRegular,
              let volume = attributes[.systemNumber] as? NSNumber,
              let number = attributes[.systemFileNumber] as? NSNumber,
              let size = attributes[.size] as? NSNumber,
              let modified = attributes[.modificationDate] as? Date else {
            return nil
        }
        return StagedFile(volume: volume.uint64Value, number: number.uint64Value, size: size.int64Value, modified: modified)
    }

    private static func validComponent(_ value: String) -> Bool {
        return !value.isEmpty && !value.hasPrefix(".") && !value.contains("/") && !value.contains("\\") && !value.contains("\0") && value.rangeOfCharacter(from: .newlines) == nil
    }

    deinit {
        self.releaseDirectory()
    }
}
