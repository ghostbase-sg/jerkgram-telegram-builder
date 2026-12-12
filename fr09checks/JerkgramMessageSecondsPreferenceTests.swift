import Foundation
import XCTest
import SwiftSignalKit
@testable import TelegramUIPreferences

final class JerkgramMessageSecondsPreferenceTests: XCTestCase {
    private final class Owner: JerkgramMessageSecondsProviding {
        let jerkgramMessageSeconds: JerkgramMessageSecondsPreference

        init(_ id: Int64, defaults: UserDefaults) {
            self.jerkgramMessageSeconds = JerkgramMessageSecondsPreference(accountPeerId: id, defaults: defaults)
        }
    }

    private let suite = "MessageSeconds." + UUID().uuidString
    private lazy var defaults = UserDefaults(suiteName: self.suite)!
    private let legacy = "jerkgram.Appearance.MessageSeconds"

    override func tearDown() {
        self.defaults.removePersistentDomain(forName: self.suite)
        super.tearDown()
    }

    func testStoredChoiceIsScopedAndDoesNotMutateLegacyProjection() {
        self.defaults.set(true, forKey: self.legacy)
        let first = Owner(11, defaults: self.defaults)
        let second = Owner(12, defaults: self.defaults)
        let preference = JerkgramMessageSecondsPreference.forContext(first)
        XCTAssertFalse(preference.current)
        preference.setEnabled(true)
        XCTAssertTrue(Owner(11, defaults: self.defaults).jerkgramMessageSeconds.current)
        XCTAssertFalse(JerkgramMessageSecondsPreference.forContext(second).current)
        preference.setEnabled(false)
        XCTAssertTrue(self.defaults.bool(forKey: self.legacy))
        XCTAssertFalse(Owner(11, defaults: self.defaults).jerkgramMessageSeconds.current)
    }

    func testRefreshAfterMigrationAndRestorePublishesOnceBeforeLayoutReads() {
        let key = "jerkgram.account.42.setting." + self.legacy
        self.defaults.set("malformed", forKey: key)
        let preference = Owner(42, defaults: self.defaults).jerkgramMessageSeconds
        var observed: [Bool] = []
        let token = preference.changes.start(next: {
            XCTAssertEqual(preference.current, $0)
            observed.append($0)
        })
        self.defaults.set(true, forKey: key)
        preference.refresh()
        preference.refresh()
        preference.setEnabled(true)
        self.defaults.set(false, forKey: key)
        preference.setEnabled(false)
        token.dispose()
        preference.setEnabled(true)
        XCTAssertEqual(observed, [false, true, false])
        XCTAssertTrue(preference.current)
    }

    func testBackgroundReaderDoesNotRequireMainQueueOrRetainAccount() {
        var owner: Owner? = Owner(11, defaults: self.defaults)
        weak var weakOwner = owner
        let preference = JerkgramMessageSecondsPreference.forContext(owner!)
        preference.setEnabled(true)
        owner = nil
        XCTAssertNil(weakOwner)
        let read = self.expectation(description: "layout read")
        DispatchQueue.global().async {
            XCTAssertTrue(preference.current)
            read.fulfill()
        }
        self.wait(for: [read], timeout: 2.0)
    }

    func testUnrelatedContextStaysNative() {
        let preference = JerkgramMessageSecondsPreference.forContext(NSObject())
        preference.setEnabled(true)
        XCTAssertFalse(preference.current)
    }
}
