import Foundation
import Darwin
import SwiftSignalKit

// This local editor admits UTF-8 .tgios-theme definitions. Wallpaper data
// follows its own native resource path. Allow 16 times the 16 KiB chat preview
// threshold for custom keys and comments. Limit input before allocating Data,
// since PresentationThemeCoder also constructs strings and nested dictionaries.
let maximumImportedThemeBytes = 256 * 1024

// The native import picker has already copied this file. Never follow a final
// symlink, fetch a remote URL or dispose the user's source. The decoder needs
// the complete bytes, but a cancelled import need not finish reading them.
func readLocalThemeCopy(_ url: URL, isCancelled: () -> Bool) -> Data? {
    guard !isCancelled(), url.isFileURL else { return nil }
    if let host = url.host, !host.isEmpty, host.lowercased() != "localhost" { return nil }
    let manager = FileManager.default
    do {
        let before = try manager.attributesOfItem(atPath: url.path)
        guard before[.type] as? FileAttributeType == .typeRegular,
              let size = (before[.size] as? NSNumber)?.int64Value, size > 0, size <= Int64(maximumImportedThemeBytes),
              let volume = before[.systemNumber] as? NSNumber,
              let number = before[.systemFileNumber] as? NSNumber,
              let modified = before[.modificationDate] as? Date else { return nil }

        let descriptor = url.withUnsafeFileSystemRepresentation { path -> Int32 in
            guard let path else { return -1 }
            return Darwin.open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)
        }
        guard descriptor >= 0 else { return nil }
        let file = FileHandle(fileDescriptor: descriptor, closeOnDealloc: true)
        defer { try? file.close() }
        var opened = stat()
        guard fstat(descriptor, &opened) == 0, opened.st_dev == volume.int32Value, opened.st_ino == number.uint64Value,
              opened.st_size == size else { return nil }
        var data = Data(capacity: Int(size))
        while Int64(data.count) < size {
            guard !isCancelled(),
                  let chunk = try file.read(upToCount: min(64 * 1024, Int(size) - data.count)), !chunk.isEmpty,
                  Int64(chunk.count) <= size - Int64(data.count) else { return nil }
            data.append(chunk)
        }
        guard !isCancelled() else { return nil }
        // A provider can overwrite the same inode and restore the old mtime.
        // Validate the open handle as well as the final directory entry.
        var finished = stat()
        guard fstat(descriptor, &finished) == 0, finished.st_size == size,
              finished.st_ctimespec.tv_sec == opened.st_ctimespec.tv_sec,
              finished.st_ctimespec.tv_nsec == opened.st_ctimespec.tv_nsec else { return nil }
        let after = try manager.attributesOfItem(atPath: url.path)
        guard after[.type] as? FileAttributeType == .typeRegular,
              after[.systemNumber] as? NSNumber == volume,
              after[.systemFileNumber] as? NSNumber == number,
              after[.modificationDate] as? Date == modified,
              (after[.size] as? NSNumber)?.int64Value == size else { return nil }
        return data
    } catch {
        return nil
    }
}

func readImportedThemeFile<Result>(_ url: URL, decode: @escaping (Data) -> Result?) -> Signal<Result?, NoError> {
    return Signal<Result?, NoError> { subscriber in
        let cancelled = Atomic(value: false)
        Queue.concurrentDefaultQueue().async {
            let data = readLocalThemeCopy(url, isCancelled: { cancelled.with { $0 } })
            guard !cancelled.with({ $0 }) else { return }
            let result = data.flatMap(decode)
            guard !cancelled.with({ $0 }) else { return }
            subscriber.putNext(result)
            subscriber.putCompletion()
        }
        return ActionDisposable {
            _ = cancelled.swap(true)
        }
    }
    |> deliverOnMainQueue
}

func readImportedThemeFile(_ url: URL) -> Signal<Data?, NoError> {
    return readImportedThemeFile(url, decode: { $0 })
}
