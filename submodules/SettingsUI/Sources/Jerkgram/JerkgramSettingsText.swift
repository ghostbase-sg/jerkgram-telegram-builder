// Jerkgram screens follow the selected Telegram interface language.
enum JerkgramSettingsText {
    case settingsTitle
    case basicFunctions
    case ghostMode
    case messages
    case appearance
    case removeSponsored
    case downloadBoost
    case downloadBoostOff
    case downloadBoostMedium
    case downloadBoostMaximum
    case downloadBoostHint
    case readGhost
    case typing
    case recording
    case uploading
    case choosingSticker
    case gameActivity
    case choosingEmoji
    case hideOnline
    case scheduledSend
    case deletedMessages
    case saveDeletedMessages
    case editHistory
    case saveEditHistory
    case savedDataHint
    case deletedReplies
    case portableReply
    case portableReplyHint
    case interface
    case hideMyPhone
    case hidePhoneHint
    case showDcs
    case registrationDate
    case telegramId
    case starsBalance
    case blockedUsers
    case hideBlockedMessages
    case hideBlockedReactions
    case profileInformation
    case showProfileInformation
    case gramBalance
    case backup
    case dataAndBackup
    case localPremium
    case unlockLocalPremium
    case localPremiumMedia
    case localProfileColors
    case localColorsEnabled
    case enhancedTranslation
    case onDeviceTranslation
    case moveAllChats
    case localSavedTags
    case mediaGlass
    case profileAvatarBackdrop
    case recoverBotInbox
    case retentionRules
    case historyDuration
    case recoveredMediaLimit

    func title(russian: Bool) -> String {
        switch self {
        case .settingsTitle: return "Jerkgram"
        case .basicFunctions: return russian ? "Основные функции" : "Basic Functions"
        case .ghostMode: return russian ? "Режим призрака" : "Ghost Mode"
        case .messages: return russian ? "Сообщения" : "Messages"
        case .appearance: return russian ? "Оформление" : "Appearance"
        case .removeSponsored: return russian ? "Убирать рекламу" : "Remove Sponsored Messages"
        case .downloadBoost: return russian ? "Ускорение загрузки" : "Download Boost"
        case .downloadBoostOff: return russian ? "Выкл." : "Off"
        case .downloadBoostMedium: return russian ? "Среднее" : "Medium"
        case .downloadBoostMaximum: return russian ? "Максимальное" : "Maximum"
        case .downloadBoostHint: return russian ? "Увеличивает параллелизм загрузки на стороне клиента. Не снимает серверные ограничения Telegram Premium. Применяется к новым сеансам загрузки." : "Increases client-side download parallelism. It does not bypass Telegram Premium server limits. Applies to new download sessions."
        case .readGhost: return russian ? "Не отмечать прочитанным" : "Don't Mark as Read"
        case .typing: return russian ? "Набор текста" : "Typing"
        case .recording: return russian ? "Запись" : "Recording"
        case .uploading: return russian ? "Загрузка" : "Uploading"
        case .choosingSticker: return russian ? "Выбор стикера" : "Choosing Sticker"
        case .gameActivity: return russian ? "Игровая активность" : "Game Activity"
        case .choosingEmoji: return russian ? "Выбор эмодзи" : "Choosing Emoji"
        case .hideOnline: return russian ? "Онлайн-статус" : "Online Status"
        case .scheduledSend: return russian ? "Отложенная отправка" : "Scheduled Send"
        case .deletedMessages: return russian ? "Удалённые сообщения" : "Deleted Messages"
        case .saveDeletedMessages: return russian ? "Сохранять удалённые" : "Save Deleted"
        case .editHistory: return russian ? "История изменений" : "Edit History"
        case .saveEditHistory: return russian ? "Сохранять историю изменений" : "Save Edit History"
        case .savedDataHint: return russian ? "Выключение функций не удаляет уже сохранённые данные." : "Disabling these features does not remove already saved data."
        case .deletedReplies: return russian ? "Удалённые ответы" : "Deleted Replies"
        case .portableReply: return russian ? "Переносимый ответ" : "Portable Reply"
        case .portableReplyHint: return russian ? "Ответ создаётся после отправки. Медиа хранится во внутреннем кэше Jerkgram до 30 дней, не более 1 ГБ. Если файл недоступен, отправляется текст." : "The reply is materialized only after Send. Media is kept only in Jerkgram's internal cache: up to 1 GB for 30 days; if bytes are unavailable, a text fallback is used."
        case .interface: return russian ? "Интерфейс" : "Interface"
        case .hideMyPhone: return russian ? "Скрывать мой номер" : "Hide My Phone Number"
        case .hidePhoneHint: return russian ? "Номер скрывается только локально в интерфейсе Jerkgram. Экран изменения профиля и смены номера остаётся доступен." : "Your phone number is hidden only locally in Jerkgram. Profile editing and number changing remain available."
        case .showDcs: return "DC"
        case .registrationDate: return russian ? "Дата регистрации" : "Registration Date"
        case .telegramId: return "Telegram ID"
        case .starsBalance: return russian ? "Баланс Stars" : "Stars Balance"
        case .blockedUsers: return russian ? "ЗАБЛОКИРОВАННЫЕ" : "BLOCKED USERS"
        case .hideBlockedMessages: return russian ? "Скрывать сообщения заблокированных" : "Hide Blocked Messages"
        case .hideBlockedReactions: return russian ? "Скрывать реакции заблокированных" : "Hide Blocked Reactions"
        case .profileInformation: return russian ? "Информация профиля" : "Profile Information"
        case .showProfileInformation: return russian ? "Показывать информацию профиля" : "Show Profile Information"
        case .gramBalance: return russian ? "Баланс GRAM" : "GRAM Balance"
        case .backup: return russian ? "Резервная копия" : "Backup"
        case .dataAndBackup: return russian ? "Данные и резервная копия" : "Data and Backup"
        case .localPremium: return russian ? "Локальный Premium" : "Local Premium"
        case .unlockLocalPremium: return russian ? "Разблокировать локальный Premium" : "Unlock Local Premium"
        case .localProfileColors: return russian ? "Локальное оформление профиля" : "Local Profile Appearance"
        case .localColorsEnabled: return russian ? "Использовать локальные цвета" : "Use Local Colors"
        case .localPremiumMedia: return russian ? "Медиа" : "Media"
        case .enhancedTranslation: return russian ? "Перевод" : "Translation"
        case .onDeviceTranslation: return russian ? "Переводить только на устройстве" : "Translate only on this device"
        case .moveAllChats: return russian ? "Перемещать папку «Все»" : "Move the All Chats folder"
        case .localSavedTags: return russian ? "Локальные теги Избранного" : "Local Saved Messages Tags"
        case .mediaGlass: return russian ? "Glass в профиле, аудио и звонках" : "Glass in Profiles, Audio and Calls"
        case .profileAvatarBackdrop: return russian ? "Предпочитать аватар как фон" : "Prefer Avatar as Background"
        case .recoverBotInbox: return russian ? "Восстановить историю бота" : "Recover Bot Inbox history"
        case .retentionRules: return russian ? "Правила хранения" : "Retention Rules"
        case .historyDuration: return russian ? "Хранить историю" : "Keep History"
        case .recoveredMediaLimit: return russian ? "Лимит восстановленных медиа" : "Recovered Media Limit"
        }
    }
}
