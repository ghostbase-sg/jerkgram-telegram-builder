import Foundation
import XCTest
import SwiftSignalKit
@testable import TelegramCore

final class JerkgramLocalEmojiStatusTimingTests: XCTestCase {
    func testExpiryEmitsFallbackAndReplacementCancelsPriorExpiry() {
        let expiry = Int32(Date().timeIntervalSince1970.rounded(.up) + 1.0)
        let timed = JerkgramLocalEmojiStatus(fileId: 55, expirationDate: expiry)
        let permanent = JerkgramLocalEmojiStatus(fileId: 66, expirationDate: nil)
        let fellBack = self.expectation(description: "timed status expired")
        let expired = timed.whileCurrent().start(next: { status in
            if status == nil {
                fellBack.fulfill()
            }
        })
        defer { expired.dispose() }

        let selection = ValuePromise(timed)
        let staleExpiry = self.expectation(description: "replacement has no stale expiry")
        staleExpiry.isInverted = true
        var received: [JerkgramLocalEmojiStatus?] = []
        let subscription = (selection.get() |> mapToSignal { $0.whileCurrent() }).start(next: { status in
            received.append(status)
            if status == nil {
                staleExpiry.fulfill()
            }
        })
        defer { subscription.dispose() }

        selection.set(permanent)
        self.wait(for: [fellBack, staleExpiry], timeout: 3.0)
        XCTAssertEqual(received, [timed, permanent])
    }
}
