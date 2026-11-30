import Foundation

let stock = JerkgramSponsoredContentSettings.defaults
precondition(stock.includes(isSponsored: true))
precondition(stock.includes(isSponsored: false))

let hidden = JerkgramSponsoredContentSettings(hideSponsoredContent: true)
precondition(!hidden.includes(isSponsored: true))
precondition(hidden.includes(isSponsored: false))

let encoded = try JSONEncoder().encode(hidden)
let decoded = try JSONDecoder().decode(JerkgramSponsoredContentSettings.self, from: encoded)
precondition(decoded == hidden)
print("Portable Swift sponsored policy: 5 checks passed")

let stockPrivacy = JerkgramPrivacySettings()
precondition(!stockPrivacy.suppressReadReceipt(isSecret: false))
precondition(stockPrivacy.automaticSchedule(now: 100, isSecret: false, hasExplicitSchedule: false) == nil)
precondition(stockPrivacy[.blockedMessages] && stockPrivacy[.blockedReactions])
print("Privacy defaults: 3 checks passed")

let legacy = [
    "jerkgram.GhostMode.TypingActions": true,
    "jerkgram.Messages.HideBlockedMessages": true,
    "jerkgram.account.101.setting.jerkgram.GhostMode.ReadMessages": true,
    "jerkgram.account.101.setting.jerkgram.Messages.HideBlockedMessages": false,
    "jerkgram.account.202.setting.jerkgram.GhostMode.ReadMessages": false,
    "jerkgram.account.202.setting.jerkgram.Messages.HideBlockedMessages": true
]
let coldA = JerkgramPrivacySettings.migrated(peerId: 101, isTesting: false) { legacy[$0] }
let coldB = JerkgramPrivacySettings.migrated(peerId: 202, isTesting: false) { legacy[$0] }
let testDC = JerkgramPrivacySettings.migrated(peerId: 101, isTesting: true) { _ in
    fatalError("Testing account must not consult the production legacy key")
}
precondition(coldA.suppressReadReceipt(isSecret: false) && !coldB.suppressReadReceipt(isSecret: false))
precondition(!coldA.suppressReadReceipt(isSecret: true))
precondition(!coldA[.blockedMessages] && coldB[.blockedMessages])
precondition(!coldA[.typing] && !coldB[.typing])
precondition(testDC == stockPrivacy)
precondition(JerkgramPrivacySettings.migrated(peerId: 101, isTesting: false) { legacy[$0] } == coldA)
let encodedPrivacy = try JSONEncoder().encode(coldA)
let reopened = try JSONDecoder().decode(JerkgramPrivacySettings.self, from: encodedPrivacy)
precondition(reopened == coldA)
print("Cold migration and account isolation: 7 checks passed")

var firstSession = JerkgramPrivacyLifetime(settings: coldA)
var secondAccount = JerkgramPrivacyLifetime(settings: coldB)
precondition(firstSession.snapshot == coldA && secondAccount.snapshot == coldB)
precondition(!firstSession.update(coldA))
firstSession.close()
precondition(firstSession.snapshot == nil)
precondition(!firstSession.update(coldA) && firstSession.snapshot == nil)
precondition(secondAccount.update(coldA) && secondAccount.snapshot == coldA)
let replacementSession = JerkgramPrivacyLifetime(settings: reopened)
precondition(replacementSession.snapshot == coldA)
precondition(!firstSession.update(coldB) && replacementSession.snapshot == coldA)
print("Switch, logout, late callbacks and reopening: 7 checks passed")

let safeLogin = JerkgramPrivacySettings.safeLogin(enabled: true)
let protections: [JerkgramPrivacySetting] = [.readMessages, .typing, .recording, .uploading, .stickers, .games, .emoji, .online]
precondition(protections.allSatisfy { safeLogin[$0] })
precondition(JerkgramPrivacySettings.safeLogin(enabled: false) == stockPrivacy)
precondition(!safeLogin[.scheduledSend])
var scheduled = stockPrivacy
scheduled[.scheduledSend] = true
precondition(scheduled.automaticSchedule(now: 100, isSecret: false, hasExplicitSchedule: false) == 112)
precondition(scheduled.automaticSchedule(now: 100, isSecret: true, hasExplicitSchedule: false) == nil)
precondition(scheduled.automaticSchedule(now: 100, isSecret: false, hasExplicitSchedule: true) == nil)
precondition(scheduled.automaticSchedule(now: Int32.max, isSecret: false, hasExplicitSchedule: false) == nil)
print("Safe Login and scheduling: 7 checks passed")

let blocked: Set<Int64> = [101, 202, 303]
precondition(!coldA.hidesBlockedMessage(author: 303, account: 101, blockedAuthors: blocked))
precondition(coldB.hidesBlockedMessage(author: 303, account: 202, blockedAuthors: blocked))
precondition(!coldB.hidesBlockedMessage(author: 202, account: 202, blockedAuthors: blocked))
precondition(!coldB.hidesBlockedMessage(author: nil, account: 202, blockedAuthors: blocked))
precondition(!coldB.hidesBlockedMessage(author: 404, account: 202, blockedAuthors: blocked))
precondition(JerkgramPrivacySettings.visibleReactionCount(total: 9, knownBlocked: 2, isSelected: false) == 7)
precondition(JerkgramPrivacySettings.visibleReactionCount(total: 1, knownBlocked: 3, isSelected: false) == 0)
precondition(JerkgramPrivacySettings.visibleReactionCount(total: 1, knownBlocked: 1, isSelected: true) == 1)
print("Blocked author and reaction projection: 8 checks passed")

let returning = JerkgramPrivacySettings.migrated(peerId: 101, isTesting: false, safeLogin: true) { legacy[$0] }
precondition(returning[.typing] && !returning[.blockedMessages])
let previouslyDisabled = JerkgramPrivacySettings.migrated(peerId: 202, isTesting: false, safeLogin: true) { legacy[$0] }
precondition(!previouslyDisabled[.readMessages] && previouslyDisabled[.typing])
let testLogin = JerkgramPrivacySettings.migrated(peerId: 101, isTesting: true, safeLogin: true) { _ in
    fatalError("Safe Login must not import production values into testing")
}
precondition(testLogin[.readMessages] && testLogin[.blockedMessages])
print("Safe Login import precedence: 3 checks passed")

runArchiveChecks()

runArchiveRetentionChecks()

runArchiveMediaChecks()

runProductPolicyChecks()

try runMediaAndBotChecks()
