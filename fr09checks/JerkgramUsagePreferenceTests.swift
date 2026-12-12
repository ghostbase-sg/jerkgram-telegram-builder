import Foundation
import XCTest
import SwiftSignalKit
@testable import SettingsUI

final class JerkgramUsagePreferenceTests: XCTestCase {
    @MainActor
    func testMissingKeyStaysOffAndExplicitChoiceSurvivesReopening() throws {
        let suite = "Usage." + UUID().uuidString
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let key = "jerkgram.telemetry.anonymous.enabled"
        let first = JerkgramUsagePreference(defaults: defaults)
        var values: [Bool] = []
        let token = first.changes.startStrict(next: { values.append($0) })
        XCTAssertEqual(values, [false])
        XCTAssertNil(defaults.object(forKey: key))
        first.set(true)
        first.set(true)
        token.dispose()
        XCTAssertEqual(values, [false, true])
        let reopened = JerkgramUsagePreference(defaults: defaults)
        let second = reopened.changes.startStrict(next: { values.append($0) })
        reopened.set(false)
        second.dispose()
        XCTAssertEqual(values, [false, true, true, false])
        XCTAssertEqual(defaults.object(forKey: key) as? Bool, false)
        XCTAssertEqual(JerkgramSettingsStrings(language: "ru-RU").usage, "Статистика использования")
        XCTAssertEqual(JerkgramSettingsStrings(language: "en").usage, "Usage Statistics")
    }
}
