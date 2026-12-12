import Foundation
import SwiftSignalKit

/// One Appearance controller. The OS is the only persistent owner.
/// The caller performs all native eligibility checks before select.
final class AppIconSelection {
    private let defaultName: String?
    private let read: () -> String?
    private let request: (String?, @escaping (Bool) -> Void) -> Void
    private let selected: ValuePromise<String?>
    private var inFlight = false

    init(defaultName: String?, read: @escaping () -> String?, request: @escaping (String?, @escaping (Bool) -> Void) -> Void) {
        self.defaultName = defaultName
        self.read = read
        self.request = request
        self.selected = ValuePromise<String?>(read() ?? defaultName, ignoreRepeated: true)
    }

    var changes: Signal<String?, NoError> {
        return self.selected.get()
    }

    func refresh() {
        precondition(Thread.isMainThread)
        self.selected.set(self.read() ?? self.defaultName)
    }

    func select(_ alternate: String?) {
        precondition(Thread.isMainThread)
        guard !self.inFlight else { return }
        let installed = self.read()
        self.selected.set(installed ?? self.defaultName)
        guard installed != alternate else { return }
        self.inFlight = true
        self.request(alternate) { [weak self] _ in
            // UIKit may complete off-main. Even on failure read the actual selection.
            Queue.mainQueue().async { [weak self] in
                guard let self else { return }
                self.inFlight = false
                self.refresh()
            }
        }
    }
}
