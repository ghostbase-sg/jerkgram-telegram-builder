#if canImport(Darwin)
import Darwin
#else
import Glibc
#endif
// Keep failures actionable even under Swift -O, where a failed precondition
// otherwise appears in the runner only as SIGTRAP. Do not skip any assertion.
private func check(_ condition: @autoclosure () -> Bool, _ message: @autoclosure () -> String = "", file: StaticString = #fileID, line: UInt = #line) {
    guard condition() else {
        FileHandle.standardError.write(Data("FAIL native-media-queue \(file):\(line): \(message())\n".utf8))
        exit(EXIT_FAILURE)
    }
}
// The same existing file may be reported by Foundation via /var or
// /private/var on macOS. Compare resolved filesystem names while the file
// still exists; lexical URL standardization does not establish identity.
private func filesystemPath(_ url: URL) -> String {
    guard let resolved = url.path.withCString({ realpath($0, nil) }) else {
        FileHandle.standardError.write(Data("FAIL native-media-queue: realpath failed for \(url.path)\n".utf8))
        exit(EXIT_FAILURE)
    }
    defer { free(resolved) }
    return String(cString: resolved)
}
// UI/account doubles provide only the production boundary's required account identity/path.
struct PeerId { let value: Int64; func toInt64() -> Int64 { value } }
struct MediaBox { let basePath: String }
struct Postbox { let mediaBox: MediaBox }
struct Account { let peerId: PeerId; let postbox: Postbox }
enum JerkgramCoreError: Error, Equatable {
    case accountScopeMismatch(expected: Int64, actual: Int64)
    case archiveOwnerUnavailable
    case retentionPolicyChanged
}
enum JerkgramRetentionRuntime {
    static var current = JerkgramRetentionConfiguration(accountPeerId: 1)
    static var compatibilityPolicy = JerkgramNativeMediaRetentionPolicy(policy: JerkgramRetentionPolicy())
    static func configuration(accountPeerId: Int64) -> JerkgramRetentionConfiguration { current }
    static func nativeMediaAccountPolicy(accountPeerId: Int64) -> JerkgramNativeMediaRetentionPolicy { compatibilityPolicy }
}
// PRODUCTION_PRUNE
private enum Cache {
    static let queueKey = DispatchSpecificKey<Bool>()
    static let queue: DispatchQueue = {
        let value = DispatchQueue(label: "fixture.native", qos: .utility)
        value.setSpecific(key: queueKey, value: true)
        return value
    }()
    // PRODUCTION_ROOT
    // Platform DP/backup APIs are outside this queue/retention fixture.
    // Record protection requests and require that they stay on the owner queue.
    static var protectionRequests: Set<String> = []
    static func protectRetained(_ url: URL) throws {
        check(DispatchQueue.getSpecific(key: queueKey) == true)
        protectionRequests.insert(filesystemPath(url))
    }
    // PRODUCTION_BOUNDARY
    static func cleanupWithInjectedFailure(account: Account, configuration: JerkgramRetentionConfiguration, error: JerkgramCoreError, onAttempt: () -> Void) throws -> Int {
        try withExclusiveAccess {
            try cleanupFiles(mediaBox: account.postbox.mediaBox, configuration: configuration,
                accountPolicy: JerkgramNativeMediaRetentionPolicy(policy: configuration.accountPolicy),
                now: Date().timeIntervalSince1970, removeFile: { _ in onAttempt(); throw error })
        }
    }
}
// Preserve an ordinary temporary directory. The protection assertions use
// filesystemPath, since even resolvingSymlinksInPath may retain Darwin aliases.
let base = FileManager.default.temporaryDirectory.resolvingSymlinksInPath().appendingPathComponent(UUID().uuidString, isDirectory: true)
try FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
defer { try? FileManager.default.removeItem(at: base) }
let account = Account(peerId: PeerId(value: 1), postbox: Postbox(mediaBox: MediaBox(basePath: base.path)))
let root = Cache.root(mediaBox: account.postbox.mediaBox)
func write(_ folder: String, _ name: String = "a.bin", ageDays: Double = 100) throws -> URL {
    let directory = root.appendingPathComponent(folder, isDirectory: true)
    try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
    let path = directory.appendingPathComponent(name)
    try Data([1,2,3]).write(to: path)
    try FileManager.default.setAttributes([.modificationDate: Date().addingTimeInterval(-ageDays * 86_400)], ofItemAtPath: path.path)
    return path
}
let expired = try write("2_0_1")
let protected = try write("3_0_1")
let unknown = try write("unknown")
// Record expected identities *before* cleanup may unlink/prune them.
let expiredIdentity = filesystemPath(expired)
let protectedIdentity = filesystemPath(protected)
let unknownIdentity = filesystemPath(unknown)
// Exercise two different path spellings of the same retained file on every
// platform, not just hosts with /var -> /private/var.
let alias = base.appendingPathComponent("alias-root")
try FileManager.default.createSymbolicLink(at: alias, withDestinationURL: root)
let aliasedProtected = alias.appendingPathComponent("3_0_1").appendingPathComponent("a.bin")
check(aliasedProtected.path != protected.path)
check(filesystemPath(aliasedProtected) == protectedIdentity, "parent alias changed file identity")
try FileManager.default.removeItem(at: alias)
let foreign = JerkgramRetentionConfiguration(accountPeerId: 99, accountPolicy: JerkgramRetentionPolicy(historyDuration: .disabled, mediaByteLimit: .disabled))
do { _ = try Cache.cleanupManually(account: account, configuration: foreign); fatalError("foreign config accepted") } catch {}
check(FileManager.default.fileExists(atPath: expired.path))
var configuration = JerkgramRetentionConfiguration(accountPeerId: 1, accountPolicy: JerkgramRetentionPolicy(historyDuration: .days30, mediaByteLimit: .unlimited), chatOverrides: [JerkgramChatRetentionOverride(chatPeerId: 3, historyDuration: .forever)])
let removed0 = try Cache.cleanupManually(account: account, configuration: configuration)
check(removed0 == 1, "first cleanup should remove exactly one file; found \(removed0); root=\(root.absoluteString)")
check(!FileManager.default.fileExists(atPath: expired.path))
check(FileManager.default.fileExists(atPath: protected.path))
check(FileManager.default.fileExists(atPath: unknown.path))
check(Cache.protectionRequests.contains(expiredIdentity), "expired file protection request missing: \(expiredIdentity); actual=\(Cache.protectionRequests.sorted())")
check(Cache.protectionRequests.contains(protectedIdentity), "retained file protection request missing: \(protectedIdentity); actual=\(Cache.protectionRequests.sorted())")
check(!Cache.protectionRequests.contains(unknownIdentity), "unknown owner must not be attributed to this policy")
// Manual cleanup must not throttle a second immediately-created eligible file.
_ = try write("2_0_1")
let removed1 = try Cache.cleanupManually(account: account, configuration: configuration)
check(removed1 == 1, "immediate repeat cleanup count=\(removed1)")
configuration.accountPolicy.historyDuration = .forever
configuration.chatOverrides = [JerkgramChatRetentionOverride(chatPeerId: 3, historyDuration: .days7)]
let removed2 = try Cache.cleanupManually(account: account, configuration: configuration)
check(removed2 == 1, "changed per-chat override cleanup count=\(removed2)")
// A fenced native owner/retention change stops the remaining removal loop.
let fencedA = try write("7_0_1")
let fencedB = try write("8_0_1")
let fenceConfig = JerkgramRetentionConfiguration(accountPeerId: 1, accountPolicy: JerkgramRetentionPolicy(historyDuration: .days7, mediaByteLimit: .unlimited))
for reason: JerkgramCoreError in [.archiveOwnerUnavailable, .retentionPolicyChanged] {
    var attempts = 0
    do {
        _ = try Cache.cleanupWithInjectedFailure(account: account, configuration: fenceConfig, error: reason, onAttempt: { attempts += 1 })
        fatalError("fenced removal accepted")
    } catch let error as JerkgramCoreError {
        check(error == reason && attempts == 1, "fenced removal must stop after one attempt; attempts=\(attempts), error=\(error)")
    }
    check(FileManager.default.fileExists(atPath: fencedA.path) && FileManager.default.fileExists(atPath: fencedB.path))
}
try FileManager.default.removeItem(at: fencedA)
try FileManager.default.removeItem(at: fencedB)
let outside = base.appendingPathComponent("outside.bin")
try Data([9]).write(to: outside)
let linkedDirectory = root.appendingPathComponent("4_0_1")
try FileManager.default.createDirectory(at: linkedDirectory, withIntermediateDirectories: true)
try FileManager.default.createSymbolicLink(at: linkedDirectory.appendingPathComponent("link.bin"), withDestinationURL: outside)
configuration.accountPolicy.mediaByteLimit = .disabled
_ = try Cache.cleanupManually(account: account, configuration: configuration)
check(FileManager.default.fileExists(atPath: outside.path))
check(FileManager.default.fileExists(atPath: linkedDirectory.appendingPathComponent("link.bin").path))
// Current stored config must retain legacy custom compatibility duration/bytes.
let legacyFile = try write("5_0_1")
JerkgramRetentionRuntime.current = configuration
JerkgramRetentionRuntime.compatibilityPolicy = JerkgramNativeMediaRetentionPolicy(policy: JerkgramRetentionPolicy(historyDuration: .forever, mediaByteLimit: .unlimited))
let compatibilityRemoved = try Cache.cleanupManually(account: account, configuration: configuration)
check(compatibilityRemoved == 0, "legacy compatibility policy unexpectedly removed \(compatibilityRemoved) files")
check(FileManager.default.fileExists(atPath: legacyFile.path))
let linkedFolder = root.appendingPathComponent("6_0_1")
let externalFolder = base.appendingPathComponent("outside-dir")
try FileManager.default.createDirectory(at: externalFolder, withIntermediateDirectories: true)
let externalFile = externalFolder.appendingPathComponent("outside.bin")
try Data([4]).write(to: externalFile)
try FileManager.default.createSymbolicLink(at: linkedFolder, withDestinationURL: externalFolder)
_ = try Cache.cleanupManually(account: account, configuration: configuration)
check(FileManager.default.fileExists(atPath: externalFile.path))
let sessionKey = DispatchSpecificKey<Bool>()
let session = DispatchQueue(label: "fixture.observer-session")
session.setSpecific(key: sessionKey, value: true)
let delayed = DispatchSemaphore(value: 0)
session.sync {
    Cache.withQueuePaused {
        check(DispatchQueue.getSpecific(key: sessionKey) == true, "Observer SQL left its session queue")
        Cache.queue.async { delayed.signal() }
        check(delayed.wait(timeout: .now() + 0.03) == .timedOut, "native preservation overlapped transaction")
    }
}
check(delayed.wait(timeout: .now() + 5) == .success, "native queue did not resume")
enum PauseFailure: Error { case expected }
do { try Cache.withQueuePaused { throw PauseFailure.expected }; fatalError("pause failure swallowed") } catch {}
let resumed = DispatchSemaphore(value: 0)
Cache.queue.async { resumed.signal() }
check(resumed.wait(timeout: .now() + 5) == .success, "throw did not release queue pause")
let directPause = Cache.withExclusiveAccess { Cache.withQueuePaused { 7 } }
check(directPause == 7)
let nested = Cache.withExclusiveAccess { Cache.withExclusiveAccess { 42 } }
check(nested == 42, "nested access deadlocked")
enum Failure: Error { case expected }
do { try Cache.withExclusiveAccess { throw Failure.expected }; fatalError("failure swallowed") } catch {}
let group = DispatchGroup()
var count = 0
for _ in 0..<20 {
    group.enter()
    DispatchQueue.global(qos: .utility).async {
        Cache.withExclusiveAccess { let previous = count; count = previous + 1 }
        group.leave()
    }
}
check(group.wait(timeout: .now() + 5) == .success)
check(count == 20, "queue did not serialize native operations")
print("PASS native cleanup account guard / actual files / overrides / immediate repeat / symlink / queue nesting")
