import Foundation

enum JerkgramArchiveMediaFiles {
    static func url(root: String, name: String) -> URL? {
        let pieces = name.split(separator: ".", omittingEmptySubsequences: false)
        guard (1 ... 2).contains(pieces.count), let stem = pieces.first, !stem.isEmpty,
              stem.utf8.allSatisfy({ $0 == 45 || (48 ... 57).contains($0) }),
              pieces.count == 1 || self.safeFileExtension(String(pieces[1])) != nil else { return nil }
        return URL(fileURLWithPath: root, isDirectory: true).deletingLastPathComponent()
            .appendingPathComponent("jerkgram-retained-media", isDirectory: true).appendingPathComponent(name)
    }

    static func safeFileExtension(_ value: String?) -> String? {
        guard let value, (1 ... 12).contains(value.utf8.count),
              value.utf8.allSatisfy({ (48 ... 57).contains($0) || (65 ... 90).contains($0) || (97 ... 122).contains($0) })
        else { return nil }
        return value.lowercased()
    }

    static func legacyFiles(root: String, peer: Int64, namespace: Int32, id: Int32) -> [URL] {
        let media = URL(fileURLWithPath: root, isDirectory: true)
        let cache = media.appendingPathComponent("ghostbase-deleted-media", isDirectory: true)
        let directory = cache.appendingPathComponent("\(peer)_\(namespace)_\(id)", isDirectory: true)
        let keys: Set<URLResourceKey> = [.isDirectoryKey, .isRegularFileKey, .isSymbolicLinkKey]
        for folder in [cache, directory] {
            guard let values = try? folder.resourceValues(forKeys: keys),
                  values.isDirectory == true, values.isSymbolicLink == false else { return [] }
        }
        let files = (try? FileManager.default.contentsOfDirectory(at: directory, includingPropertiesForKeys: Array(keys), options: [.skipsHiddenFiles])) ?? []
        return files.filter { file in
            guard let values = try? file.resourceValues(forKeys: keys) else { return false }
            return values.isRegularFile == true && values.isSymbolicLink == false
        }.sorted { $0.lastPathComponent < $1.lastPathComponent }
    }

    static func size(_ path: String) -> Int64? {
        guard let values = try? URL(fileURLWithPath: path).resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
              values.isRegularFile == true, let size = values.fileSize, size > 0 else { return nil }
        return Int64(size)
    }

    static func retain(_ source: String, root: String, name: String) -> Bool {
        guard let destination = self.url(root: root, name: name) else { return false }
        let fm = FileManager.default
        do {
            try fm.createDirectory(at: destination.deletingLastPathComponent(), withIntermediateDirectories: true)
            try fm.linkItem(at: URL(fileURLWithPath: source), to: destination)
            return true
        } catch {
            // Retry after an aborted transaction can safely reuse a link to the
            // same completed MediaBox inode.
            let old = try? fm.attributesOfItem(atPath: destination.path)
            let current = try? fm.attributesOfItem(atPath: source)
            guard let inode = old?[.systemFileNumber] as? NSNumber,
                  let device = old?[.systemNumber] as? NSNumber else { return false }
            return inode == current?[.systemFileNumber] as? NSNumber && device == current?[.systemNumber] as? NSNumber
        }
    }
}
