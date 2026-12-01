import SwiftSignalKit
import XCTest
@testable import TelegramCore

final class JerkgramAccountPrivacyTests: XCTestCase {
    func testSponsoredVisibilityIsPublishedOnlyByTheOwningAccount() {
        let account = JerkgramAccountPrivacy(settings: JerkgramPrivacySettings())
        let other = JerkgramAccountPrivacy(settings: JerkgramPrivacySettings())
        let hidden = self.expectation(description: "paid projection changes on its owning account")
        let visibleAgain = self.expectation(description: "logout clears the projection")
        var observedHidden = false
        let subscription = account.sponsoredSignal.start(next: { value in
            if value {
                observedHidden = true
                hidden.fulfill()
            } else if observedHidden {
                visibleAgain.fulfill()
            }
        })
        defer { subscription.dispose() }
        account.didCommitSponsoredVisibility(true)
        self.wait(for: [hidden], timeout: 3)
        XCTAssertTrue(account.hidesSponsoredContent)
        XCTAssertFalse(other.hidesSponsoredContent)
        XCTAssertEqual(account.savedTagsRevision, 0)
        account.close()
        account.didCommitSponsoredVisibility(true)
        self.wait(for: [visibleAgain], timeout: 3)
        XCTAssertFalse(account.hidesSponsoredContent)
    }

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
