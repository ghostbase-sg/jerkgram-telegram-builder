import Foundation
import SwiftSignalKit

@main
struct QueuedSignalChecks {
    static func main() {
        let queue = Queue(name: "QueuedSignalChecks")
        // Hold the worker while the caller cancels an entire batch.
        let release = DispatchSemaphore(value: 0)
        queue.async { release.wait() }
        let neverStart = Signal<Int, NoError> { _ in
            preconditionFailure("disposed before start")
        } |> runOn(queue)
        for _ in 0 ..< 1_000 {
            neverStart.startStrict().dispose()
        }
        release.signal()
        queue.sync {}

        // Dispose after entry but before the inner token exists. No callback
        // may outlive the subscriber, and the token must be disposed once.
        for _ in 0 ..< 100 {
            let entered = DispatchSemaphore(value: 0)
            let leave = DispatchSemaphore(value: 0)
            let releases = Atomic(value: 0)
            let operation = Signal<Int, NoError> { subscriber in
                entered.signal()
                leave.wait()
                subscriber.putNext(1)
                return ActionDisposable { _ = releases.modify { $0 + 1 } }
            } |> runOn(queue)
            let token = operation.startStrict(next: { _ in preconditionFailure("stale callback") })
            precondition(entered.wait(timeout: .now() + 5) == .success)
            token.dispose()
            leave.signal()
            queue.sync {}
            precondition(releases.with { $0 } == 1)
        }
        queue.sync {
            var events: [Int] = []
            let operation = Signal<Int, NoError> { subscriber in
                subscriber.putNext(42)
                subscriber.putCompletion()
                return ActionDisposable { events.append(-1) }
            } |> runOn(queue)
            let token = operation.startStrict(next: { events.append($0) }, completed: { events.append(0) })
            precondition(events == [42, 0, -1])
            token.dispose()
            precondition(events == [42, 0, -1])
        }

        // The outer operation has already returned a token for the queued
        // inner subscription when cancellation crosses the two queues.
        let inner = Queue(name: "QueuedSignalChecks.inner")
        let resume = DispatchSemaphore(value: 0)
        inner.async { resume.wait() }
        let nested = Signal<Int, NoError> { _ in
            preconditionFailure("disposed inside nested runOn")
        } |> runOn(inner) |> runOn(queue)
        for _ in 0 ..< 100 {
            let token = nested.startStrict()
            queue.sync {}
            token.dispose()
        }
        resume.signal()
        inner.sync {}
        print("PASS 1000 pre-start, 100 in-flight, 100 nested cancellations, inline completion and single release")
    }
}
