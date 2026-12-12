import XCTest
@testable import SettingsUI

final class JerkgramSettingsStringsTests: XCTestCase {
    func testNativeLocaleAndEnglishFallback() {
        for language in ["ru", "RU-ru", "ru_RU"] {
            XCTAssertEqual(JerkgramSettingsStrings(language: language).about, "О Jerkgram")
        }
        for language in ["en", "de", "rug", ""] {
            XCTAssertEqual(JerkgramSettingsStrings(language: language).about, "About")
        }
    }

    func testLocalPhoneChoiceExplainsScopeAndKeepsEditingAvailable() {
        let ru = JerkgramSettingsStrings(language: "RU_ru")
        XCTAssertEqual(ru.hideMyPhone, "Скрывать мой номер")
        XCTAssertTrue(ru.hidePhoneHint.contains("только на этом устройстве"))
        XCTAssertTrue(ru.hidePhoneHint.contains("Конфиденциальность"))
        XCTAssertTrue(ru.hidePhoneHint.contains("Изменение профиля и номера"))
        let fallback = JerkgramSettingsStrings(language: "rug")
        XCTAssertEqual(fallback.hideMyPhone, "Hide My Phone Number")
        XCTAssertTrue(fallback.hidePhoneHint.contains("this device only"))
        XCTAssertTrue(fallback.hidePhoneHint.contains("Privacy and Security"))
        XCTAssertTrue(fallback.hidePhoneHint.contains("edit your profile and change your number"))
    }

    func testSendStyleDescriptionFollowsInterfaceLanguage() {
        let ru = JerkgramSettingsStrings(language: "ru-RU")
        let en = JerkgramSettingsStrings(language: "en")
        XCTAssertEqual(ru.textSending, "Отправка текста")
        XCTAssertEqual(ru.sendStyleHint, "Стиль применяется после нажатия кнопки отправки.")
        XCTAssertEqual(en.textSending, "Text Sending")
        XCTAssertEqual(en.sendStyleHint, "The style is applied after tapping the send button.")
    }

    func testTimeAndProfileLocaleFallback() {
        let ru = JerkgramSettingsStrings(language: "RU_ru")
        XCTAssertEqual(ru.messageSeconds, "Секунды в сообщениях")
        XCTAssertEqual(ru.glass, "Эффект фона профиля")
        let fallback = JerkgramSettingsStrings(language: "rug")
        XCTAssertEqual(fallback.messageSeconds, "Message Seconds")
        XCTAssertEqual(fallback.glass, "Profile Background Effect")
    }

    func testNoFabricatedVersionOnRawBuild() {
        let version = JerkgramReleaseIdentity(info: ["CFBundleShortVersionString": "13.5", "CFBundleVersion": " 203 ", "JerkgramProductDisplayVersion": "$(PRODUCT_VERSION)"])
        XCTAssertNil(version.displayVersion)
        XCTAssertNil(version.technicalVersion)
        XCTAssertEqual(version.telegramBase, "13.5")
        XCTAssertEqual(version.build, "203")
    }

    func testLocalizedHeaderDoesNotExposeTechnicalVersionOrLoseLeadingZeros() {
        let version = JerkgramReleaseIdentity(info: ["JerkgramProductDisplayVersion": "2 beta", "JerkgramProductTechnicalVersion": "hidden", "CFBundleVersion": "001", "CFBundleShortVersionString": "13.5"])
        XCTAssertEqual(JerkgramSettingsStrings(language: "RU_ru-raw").releaseDetails(version), "Версия Jerkgram: 2 beta\nСборка: 001\nБаза Telegram: 13.5")
        XCTAssertEqual(JerkgramSettingsStrings(language: "unknown").releaseDetails(version), "Jerkgram Version: 2 beta\nBuild: 001\nTelegram Base: 13.5")
    }

    func testMissingReleaseFieldsLeaveNoEmptyLabels() {
        let strings = JerkgramSettingsStrings(language: "ru-raw")
        XCTAssertEqual(strings.releaseDetails(JerkgramReleaseIdentity(info: [:])), "")
        XCTAssertEqual(strings.releaseDetails(JerkgramReleaseIdentity(info: ["CFBundleVersion": "1"])), "Сборка: 1")
    }

    func testSeparateVersionFields() {
        let version = JerkgramReleaseIdentity(info: ["JerkgramProductDisplayVersion": "2.0.0 beta", "JerkgramProductTechnicalVersion": "2.0.0", "CFBundleVersion": " ", "CFBundleShortVersionString": 135])
        XCTAssertEqual(version.displayVersion, "2.0.0 beta")
        XCTAssertEqual(version.technicalVersion, "2.0.0")
        XCTAssertNil(version.telegramBase)
        XCTAssertNil(version.build)
    }
}
