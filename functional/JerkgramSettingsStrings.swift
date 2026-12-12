import Foundation

/// Ordinary settings copy follows the current Telegram interface language.
struct JerkgramSettingsStrings {
    private let russian: Bool

    init(language: String) {
        self.russian = language.prefix { $0 != "-" && $0 != "_" }.lowercased() == "ru"
    }

    var about: String { self.russian ? "О Jerkgram" : "About Jerkgram" }
    var support: String { self.russian ? "Сообщество и поддержка" : "Community and Support" }
    var channel: String { self.russian ? "Канал Jerkgram" : "Jerkgram Channel" }
    var community: String { self.russian ? "Сообщество" : "Community" }
    var build: String { self.russian ? "Сборка" : "Build" }
    var base: String { self.russian ? "На основе Telegram" : "Telegram Base" }
    var memory: String { self.russian ? "Память приложения под часами" : "App memory under clock" }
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
