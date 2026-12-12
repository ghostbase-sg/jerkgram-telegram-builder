import Foundation
import SwiftSignalKit

// The native import picker has already copied this file. Never open a remote URL,
// delete the user's original or hold an editor reference from the worker.
func readImportedThemeFile(_ url: URL) -> Signal<Data?, NoError> {
    return Signal<Data?, NoError> { subscriber in
        Queue.concurrentDefaultQueue().async {
            let data = url.isFileURL ? (try? Data(contentsOf: url)) : nil
            subscriber.putNext(data)
            subscriber.putCompletion()
        }
        // Disposal suppresses delivery. An in-progress Foundation read can finish.
        return EmptyDisposable
    }
    |> deliverOnMainQueue
}
