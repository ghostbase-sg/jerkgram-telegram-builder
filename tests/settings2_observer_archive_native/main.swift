import Foundation

// Only Account/registry/store admission dependencies are doubles. The archive
// operation method and DispatchQueue nesting are extracted unchanged from source.
final class Account {}
final class JerkgramProfileHistoryStore {}
enum JerkgramProfileArchiveError: Error { case sessionUnavailable, storageFailure }
final class Admission {
    var current = true
    func isCurrent(_ generation: UInt64) -> Bool { current && generation == 1 }
}
final class JerkgramProfileObserverRegistry {
    static let shared = JerkgramProfileObserverRegistry()
    weak var active: Session?
    func session(account: Account) -> Session? { active }
}
final class Session {
    weak var account: Account?
    let queue = DispatchQueue(label: "fixture.observer.archive")
    let queueKey = DispatchSpecificKey<Bool>()
    let admission = Admission()
    var store: JerkgramProfileHistoryStore? = JerkgramProfileHistoryStore()
    var pendingGap = 0
    var drains: [Int] = []
    let resumed = DispatchSemaphore(value: 0)
    init(account: Account) {
        self.account = account
        self.queue.setSpecific(key: queueKey, value: true)
    }
    func token() -> UInt64 { 1 }
    func drain(generation: UInt64, maximumEvents: Int = 256, reschedule: Bool = true) {
        precondition(DispatchQueue.getSpecific(key: queueKey) == true)
        self.drains.append(maximumEvents)
        if maximumEvents == 256 { self.resumed.signal() }
    }
    // PRODUCTION_ARCHIVE_PERFORM
}
let account = Account()
let session = Session(account: account)
JerkgramProfileObserverRegistry.shared.active = session
let done = DispatchSemaphore(value: 0)
session.archivePerform(account: account, operation: { store, validate in
    precondition(DispatchQueue.getSpecific(key: session.queueKey) == true)
    precondition(store === session.store && session.drains == [4096])
    try validate()
    return 42
}, completion: { result in
    guard case .success(42) = result else { fatalError("archive operation failed") }
    done.signal()
})
precondition(done.wait(timeout: .now() + 5) == .success)
precondition(session.resumed.wait(timeout: .now() + 5) == .success)
session.queue.sync { precondition(session.drains == [4096, 256]) }
let foreign = Account()
session.archivePerform(account: foreign, operation: { _, _ -> Int in
    fatalError("foreign account reached archive operation")
}, completion: { result in
    guard case .failure(JerkgramProfileArchiveError.sessionUnavailable) = result else { fatalError("foreign account accepted") }
    done.signal()
})
precondition(done.wait(timeout: .now() + 5) == .success)
session.queue.sync { session.pendingGap = 1 }
session.archivePerform(account: account, operation: { _, _ -> Int in
    fatalError("pending capture gap reached archive operation")
}, completion: { result in
    guard case .failure(JerkgramProfileArchiveError.storageFailure) = result else { fatalError("capture gap accepted") }
    done.signal()
})
precondition(done.wait(timeout: .now() + 5) == .success)
precondition(session.resumed.wait(timeout: .now() + 5) == .success)
session.queue.sync { precondition(session.drains == [4096, 256, 4096, 256]) }
print("PASS actual Observer archive method: Swift capture ownership, queue confinement, drain ordering, account guard and pending gap")
