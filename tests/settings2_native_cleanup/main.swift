#if canImport(Darwin)
import Darwin
#else
import Glibc
#endif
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
    static func root(mediaBox: MediaBox) -> URL {
        URL(fileURLWithPath: mediaBox.basePath).appendingPathComponent("ghostbase-deleted-media")
    }
    // Platform DP/backup APIs are outside this queue/retention fixture.
    // Record protection requests and require that they stay on the owner queue.
    static var protectionRequests: Set<String> = []
    static func protectRetained(_ url: URL) throws {
        precondition(DispatchQueue.getSpecific(key: queueKey) == true)
        protectionRequests.insert(url.path)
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
let base = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
try FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
defer { try? FileManager.default.removeItem(at: base) }
let account = Account(peerId: PeerId(value: 1), postbox: Postbox(mediaBox: MediaBox(basePath: base.path)))
let root = Cache.root(mediaBox: account.postbox.mediaBox)
func write(_ folder: String, _ name: String = "a.bin", ageDays: Double = 100) throws -> URL {
    let directory = root.appendingPathComponent(folder)
    try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
    let path = directory.appendingPathComponent(name)
    try Data([1,2,3]).write(to: path)
    try FileManager.default.setAttributes([.modificationDate: Date().addingTimeInterval(-ageDays * 86_400)], ofItemAtPath: path.path)
    return path
}
let expired = try write("2_0_1")
let protected = try write("3_0_1")
let unknown = try write("unknown")
let foreign = JerkgramRetentionConfiguration(accountPeerId: 99, accountPolicy: JerkgramRetentionPolicy(historyDuration: .disabled, mediaByteLimit: .disabled))
do { _ = try Cache.cleanupManually(account: account, configuration: foreign); fatalError("foreign config accepted") } catch {}
precondition(FileManager.default.fileExists(atPath: expired.path))
var configuration = JerkgramRetentionConfiguration(accountPeerId: 1, accountPolicy: JerkgramRetentionPolicy(historyDuration: .days30, mediaByteLimit: .unlimited), chatOverrides: [JerkgramChatRetentionOverride(chatPeerId: 3, historyDuration: .forever)])
let removed0 = try Cache.cleanupManually(account: account, configuration: configuration)
precondition(removed0 == 1)
precondition(!FileManager.default.fileExists(atPath: expired.path))
precondition(FileManager.default.fileExists(atPath: protected.path))
precondition(FileManager.default.fileExists(atPath: unknown.path))
precondition(Cache.protectionRequests.contains(expired.path))
precondition(Cache.protectionRequests.contains(protected.path))
precondition(!Cache.protectionRequests.contains(unknown.path))
// Manual cleanup must not throttle a second immediately-created eligible file.
_ = try write("2_0_1")
let removed1 = try Cache.cleanupManually(account: account, configuration: configuration)
precondition(removed1 == 1)
configuration.accountPolicy.historyDuration = .forever
configuration.chatOverrides = [JerkgramChatRetentionOverride(chatPeerId: 3, historyDuration: .days7)]
let removed2 = try Cache.cleanupManually(account: account, configuration: configuration)
precondition(removed2 == 1)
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
        precondition(error == reason && attempts == 1)
    }
    precondition(FileManager.default.fileExists(atPath: fencedA.path) && FileManager.default.fileExists(atPath: fencedB.path))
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
precondition(FileManager.default.fileExists(atPath: outside.path))
precondition(FileManager.default.fileExists(atPath: linkedDirectory.appendingPathComponent("link.bin").path))
// Current stored config must retain legacy custom compatibility duration/bytes.
let legacyFile = try write("5_0_1")
JerkgramRetentionRuntime.current = configuration
JerkgramRetentionRuntime.compatibilityPolicy = JerkgramNativeMediaRetentionPolicy(policy: JerkgramRetentionPolicy(historyDuration: .forever, mediaByteLimit: .unlimited))
let compatibilityRemoved = try Cache.cleanupManually(account: account, configuration: configuration)
precondition(compatibilityRemoved == 0)
precondition(FileManager.default.fileExists(atPath: legacyFile.path))
let linkedFolder = root.appendingPathComponent("6_0_1")
let externalFolder = base.appendingPathComponent("outside-dir")
try FileManager.default.createDirectory(at: externalFolder, withIntermediateDirectories: true)
let externalFile = externalFolder.appendingPathComponent("outside.bin")
try Data([4]).write(to: externalFile)
try FileManager.default.createSymbolicLink(at: linkedFolder, withDestinationURL: externalFolder)
_ = try Cache.cleanupManually(account: account, configuration: configuration)
precondition(FileManager.default.fileExists(atPath: externalFile.path))
let sessionKey = DispatchSpecificKey<Bool>()
let session = DispatchQueue(label: "fixture.observer-session")
session.setSpecific(key: sessionKey, value: true)
let delayed = DispatchSemaphore(value: 0)
session.sync {
    Cache.withQueuePaused {
        precondition(DispatchQueue.getSpecific(key: sessionKey) == true, "Observer SQL left its session queue")
        Cache.queue.async { delayed.signal() }
        precondition(delayed.wait(timeout: .now() + 0.03) == .timedOut, "native preservation overlapped transaction")
    }
}
precondition(delayed.wait(timeout: .now() + 5) == .success, "native queue did not resume")
enum PauseFailure: Error { case expected }
do { try Cache.withQueuePaused { throw PauseFailure.expected }; fatalError("pause failure swallowed") } catch {}
let resumed = DispatchSemaphore(value: 0)
Cache.queue.async { resumed.signal() }
precondition(resumed.wait(timeout: .now() + 5) == .success, "throw did not release queue pause")
let directPause = Cache.withExclusiveAccess { Cache.withQueuePaused { 7 } }
precondition(directPause == 7)
let nested = Cache.withExclusiveAccess { Cache.withExclusiveAccess { 42 } }
precondition(nested == 42, "nested access deadlocked")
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
precondition(group.wait(timeout: .now() + 5) == .success)
precondition(count == 20, "queue did not serialize native operations")
print("PASS native cleanup account guard / actual files / overrides / immediate repeat / symlink / queue nesting")
