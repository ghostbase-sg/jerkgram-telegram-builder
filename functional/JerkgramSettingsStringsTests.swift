import XCTest
@testable import SettingsUI

final class JerkgramSettingsStringsTests: XCTestCase {
    func testNativeLocaleAndEnglishFallback() {
        for language in ["ru", "RU-ru", "ru_RU"] {
            XCTAssertEqual(JerkgramSettingsStrings(language: language).about, "О Jerkgram")
        }
        for language in ["en", "de", "rug", ""] {
            XCTAssertEqual(JerkgramSettingsStrings(language: language).about, "About Jerkgram")
        }
    }

    func testNoFabricatedVersionOnRawBuild() {
        let version = JerkgramReleaseIdentity(info: ["CFBundleShortVersionString": "13.5", "CFBundleVersion": " 203 ", "JerkgramProductDisplayVersion": "$(PRODUCT_VERSION)"])
        XCTAssertNil(version.displayVersion)
        XCTAssertNil(version.technicalVersion)
        XCTAssertEqual(version.telegramBase, "13.5")
        XCTAssertEqual(version.build, "203")
    }

    func testSeparateVersionFields() {
        let version = JerkgramReleaseIdentity(info: ["JerkgramProductDisplayVersion": "2.0.0 beta", "JerkgramProductTechnicalVersion": "2.0.0", "CFBundleVersion": " ", "CFBundleShortVersionString": 135])
        XCTAssertEqual(version.displayVersion, "2.0.0 beta")
        XCTAssertEqual(version.technicalVersion, "2.0.0")
        XCTAssertNil(version.telegramBase)
        XCTAssertNil(version.build)
    }
}
