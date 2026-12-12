import Foundation

/// Ordinary settings copy follows the current Telegram interface language.
struct JerkgramSettingsStrings {
    let russian: Bool

    init(language: String) {
        self.russian = language.prefix { $0 != "-" && $0 != "_" }.lowercased() == "ru"
    }

    var about: String { self.russian ? "О Jerkgram" : "About" }
    var support: String { self.russian ? "Поддержать проект" : "Support the Project" }
    var privacy: String { self.russian ? "КОНФИДЕНЦИАЛЬНОСТЬ" : "PRIVACY" }
    var usage: String { self.russian ? "Статистика использования" : "Usage Statistics" }
    var usageNote: String {
        return self.russian
            ? "Выбор сохраняется на этом устройстве для всех аккаунтов. Эта версия Jerkgram не собирает и не отправляет статистику использования. Выключение не удаляет данные, отправленные ранее."
            : "Your choice is saved on this device for all accounts. This version of Jerkgram does not collect or send usage statistics. Turning this off does not delete data sent previously."
    }
    var channel: String { self.russian ? "Канал Jerkgram" : "Jerkgram Channel" }
    var community: String { self.russian ? "Сообщество" : "Community" }
    var version: String { self.russian ? "Версия Jerkgram" : "Jerkgram Version" }
    var build: String { self.russian ? "Сборка" : "Build" }
    var base: String { self.russian ? "База Telegram" : "Telegram Base" }
    var textSending: String { self.russian ? "Отправка текста" : "Text Sending" }
    var sendStyleHint: String {
        self.russian ? "Стиль применяется после нажатия кнопки отправки." : "The style is applied after tapping the send button."
    }
    var hideMyPhone: String { self.russian ? "Скрывать мой номер" : "Hide My Phone Number" }
    var hidePhoneHint: String {
        self.russian
            ? "Номер скрывается только на этом устройстве. Видимость номера для других пользователей Telegram настраивается в разделе «Конфиденциальность». Изменение профиля и номера остаётся доступно."
            : "Hides your number on this device only. To change who can see your number, use Telegram’s Privacy and Security settings. You can still edit your profile and change your number."
    }
    var messageSeconds: String { self.russian ? "Секунды в сообщениях" : "Message Seconds" }
    var glass: String { self.russian ? "Эффект фона профиля" : "Profile Background Effect" }
    #if DEBUG || JERKGRAM_PERF_AUDIT
    var diagnostics: String { self.russian ? "Локальная диагностика" : "Local Diagnostics" }
    #endif
    var memory: String { self.russian ? "Показывать RAM под часами" : "Show RAM Under Clock" }

    // Versions and build IDs are opaque strings, never locale-formatted numbers.
    func releaseDetails(_ identity: JerkgramReleaseIdentity) -> String {
        var lines: [String] = []
        if let value = identity.displayVersion {
            lines.append("\(self.version): \(value)")
        }
        if let value = identity.build {
            lines.append("\(self.build): \(value)")
        }
        if let value = identity.telegramBase {
            lines.append("\(self.base): \(value)")
        }
        return lines.joined(separator: "\n")
    }
}

/// Only read public metadata of this process. A raw Telegram build has no Jerkgram version.
struct JerkgramReleaseIdentity: Equatable {
    static let current = JerkgramReleaseIdentity(info: Bundle.main.infoDictionary ?? [:])

    let displayVersion: String?
    let technicalVersion: String?
    let build: String?
    let telegramBase: String?

    init(info: [String: Any]) {
        func field(_ key: String) -> String? {
            guard let raw = info[key] as? String else { return nil }
            let value = raw.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !value.isEmpty, !value.contains("$("), !value.contains("${") else { return nil }
            return value
        }
        self.displayVersion = field("JerkgramProductDisplayVersion")
        self.technicalVersion = field("JerkgramProductTechnicalVersion")
        self.build = field("CFBundleVersion")
        self.telegramBase = field("CFBundleShortVersionString")
    }
}
