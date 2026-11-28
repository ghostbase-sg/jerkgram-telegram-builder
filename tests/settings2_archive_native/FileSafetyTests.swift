// Production Foundation/CryptoKit helpers are prepended by the native runner.
@main struct ArchiveFileSafetyTests {
    static func main() throws {
        let manager = FileManager.default
        let root = manager.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try manager.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? manager.removeItem(at: root) }
        let file = root.appendingPathComponent("payload")
        let data = Data(repeating: 0x41, count: 5 * 1024 * 1024 + 17)
        try data.write(to: file)
        let digest = try jerkgramArchiveFileDigest(file)
        precondition(digest.0 == Int64(data.count))
        precondition(digest.1 == CryptoKit.SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined())
        func rejects(_ body: () throws -> Void) {
            do { try body(); preconditionFailure("unsafe path accepted") } catch {}
        }
        try jerkgramArchiveMediaPath("123_0_42/photo.jpg")
        for path in ["../x", "123_0_42/../x", "folder/photo.jpg", "123_0_42/.import-partial", "123_0_42/a/b"] { rejects { try jerkgramArchiveMediaPath(path) } }
        try jerkgramArchiveCanonicalMediaPath("accounts/1/media/photo.jpg", accountPeerId: 1)
        for path in ["accounts/2/media/a", "accounts/1/events.jsonl", "accounts/1/events.index.jsonl", "accounts/1/retention.json", "accounts/1/media/../../key"] { rejects { try jerkgramArchiveCanonicalMediaPath(path, accountPeerId: 1) } }
        let link = root.appendingPathComponent("alias")
        try manager.createSymbolicLink(at: link, withDestinationURL: root)
        rejects { _ = try jerkgramArchiveOwnedPath(root: root, relative: "alias/payload") }
        rejects { _ = try jerkgramArchiveFileDigest(link) }
        let hard = root.appendingPathComponent("hard")
        try manager.linkItem(at: file, to: hard)
        rejects { _ = try jerkgramArchiveFileDigest(file) }
        print("PASS actual archive hashing and paths: streamed SHA256, roots, symlinks, hard links, reserved stores and account boundaries")
    }
}
