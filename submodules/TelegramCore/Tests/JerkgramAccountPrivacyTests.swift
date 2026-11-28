import SwiftSignalKit
import XCTest
@testable import TelegramCore

final class JerkgramAccountPrivacyTests: XCTestCase {
    func testCommittedSettingsReachOnlyTheirAccount() {
        let first = JerkgramAccountPrivacy(settings: JerkgramPrivacySettings())
        var otherSettings = JerkgramPrivacySettings()
        otherSettings[.blockedMessages] = false
        let second = JerkgramAccountPrivacy(settings: otherSettings)
        var changedSettings = JerkgramPrivacySettings()
        changedSettings[.readMessages] = true
        let published = self.expectation(description: "first account published its new snapshot")
        let disposable = first.signal.start(next: { snapshot in
            if snapshot?[.readMessages] == true {
                published.fulfill()
            }
        })
        defer { disposable.dispose() }

        first.didCommit(changedSettings)
        XCTAssertEqual(first.snapshot, changedSettings)
        XCTAssertEqual(second.snapshot, otherSettings)
        self.wait(for: [published], timeout: 3.0)
    }

    func testClosedOwnerRejectsDelayedCommitAndNewOwnerStartsFresh() {
        let old = JerkgramAccountPrivacy(settings: JerkgramPrivacySettings.safeLogin(enabled: true))
        let replacement = JerkgramAccountPrivacy(settings: JerkgramPrivacySettings())
        let closed = self.expectation(description: "old account published closed")
        let disposable = old.signal.start(next: { snapshot in
            if snapshot == nil { closed.fulfill() }
        })
        defer { disposable.dispose() }

        old.close()
        old.didCommit(JerkgramPrivacySettings())
        XCTAssertNil(old.snapshot)
        XCTAssertEqual(replacement.snapshot, JerkgramPrivacySettings())
        self.wait(for: [closed], timeout: 3.0)
    }
}
