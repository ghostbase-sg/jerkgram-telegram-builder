import Postbox
import XCTest
@testable import TelegramCore

final class JerkgramSponsoredContentTests: XCTestCase {
    func testMissingPreferenceUsesOfficialDefaults() {
        let state = JerkgramSponsoredContentSettings.decode(nil)
        XCTAssertFalse(state.hideSponsoredContent)
        XCTAssertTrue(state.includes(isSponsored: true))
        XCTAssertTrue(state.includes(isSponsored: false))
    }

    func testPaidContentAndRecommendationsAreDifferent() {
        let enabled = JerkgramSponsoredContentSettings(hideSponsoredContent: true)
        XCTAssertFalse(enabled.includes(isSponsored: true))
        XCTAssertTrue(enabled.includes(isSponsored: false))
    }

    func testReopeningTypedPreferenceDoesNotChangeAnUnconfiguredAccount() {
        let enabled = JerkgramSponsoredContentSettings(hideSponsoredContent: true)
        let persisted: PreferencesEntry? = PreferencesEntry(enabled)
        XCTAssertEqual(JerkgramSponsoredContentSettings.decode(persisted), enabled)
        XCTAssertEqual(JerkgramSponsoredContentSettings.decode(nil), .defaults)
    }
}
