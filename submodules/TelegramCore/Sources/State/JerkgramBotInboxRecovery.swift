import Foundation
import Postbox
import SwiftSignalKit
internal import TelegramApi

private struct JerkgramBotInboxProgress: Codable, Equatable {
    static let key = applicationSpecificPreferencesKey(0x4a4c)

    let record: Int64
    let peer: Int64
    let testing: Bool
    var cursor: JerkgramBotHistoryCursor
    var finished: Bool

    init(account: Account) {
        self.record = account.id.int64
        self.peer = account.peerId.toInt64()
        self.testing = account.testingEnvironment
        self.cursor = .start
        self.finished = false
    }

    func belongs(to account: Account) -> Bool {
        return self.record == account.id.int64 && self.peer == account.peerId.toInt64() && self.testing == account.testingEnvironment
    }
}

public enum JerkgramBotInboxRecoveryError: Error {
    case unavailable
    case historyUnavailable
}

public struct JerkgramBotInboxRecoveryResult {
    public let inserted: Int
    public let finished: Bool
}

private extension JerkgramBotHistoryCursor {
    init(_ state: Api.updates.State) {
        switch state {
        case let .state(value):
            self.init(pts: value.pts, qts: value.qts, date: value.date, seq: value.seq)
        }
    }
}

public extension Account {
    // One explicitly requested page at a time. Live pts/qts and update replay
    // are not involved in historical recovery.
    func recoverJerkgramBotInboxPage() -> Signal<JerkgramBotInboxRecoveryResult, JerkgramBotInboxRecoveryError> {
        guard self.isJerkgramBot, !self.supplementary else { return .fail(.unavailable) }
        return Signal { subscriber in
            let id = UUID()
            let admitted = self.jerkgramBotRecoveryId.modify { current in current ?? id } == id
            guard admitted else {
                subscriber.putError(.unavailable)
                return EmptyDisposable
            }
            func release() {
                _ = self.jerkgramBotRecoveryId.modify { $0 == id ? nil : $0 }
            }
            let work = MetaDisposable()
            let lifetime = (self.jerkgramPrivacySettings |> filter { $0 == nil } |> take(1)).start(next: { _ in
                release()
                work.dispose()
                subscriber.putError(.unavailable)
            })
            work.set((self.recoverJerkgramBotInboxPage(id: id)
            |> timeout(30, queue: .concurrentDefaultQueue(), alternate: .fail(.unavailable))).start(next: subscriber.putNext, error: { error in
                release()
                subscriber.putError(error)
            }, completed: {
                release()
                subscriber.putCompletion()
            }))
            return ActionDisposable {
                release()
                lifetime.dispose()
                work.dispose()
            }
        }
    }

    private func recoverJerkgramBotInboxPage(id: UUID) -> Signal<JerkgramBotInboxRecoveryResult, JerkgramBotInboxRecoveryError> {
        guard self.isJerkgramBot, !self.supplementary, self.jerkgramPrivacy.snapshot != nil else { return .fail(.unavailable) }
        return self.postbox.transaction { transaction -> JerkgramBotInboxProgress in
            return self.botInboxProgress(transaction)
        }
        |> castError(JerkgramBotInboxRecoveryError.self)
        |> mapToSignal { progress -> Signal<JerkgramBotInboxRecoveryResult, JerkgramBotInboxRecoveryError> in
            guard self.jerkgramBotRecoveryId.with({ $0 }) == id, self.jerkgramPrivacy.snapshot != nil else { return .fail(.unavailable) }
            if progress.finished { return .single(JerkgramBotInboxRecoveryResult(inserted: 0, finished: true)) }
            let cursor = progress.cursor
            return self.network.request(Api.functions.updates.getDifference(flags: 1 << 1, pts: cursor.pts, ptsLimit: 64, ptsTotalLimit: nil, date: cursor.date, qts: cursor.qts, qtsLimit: nil), automaticFloodWait: false)
            |> mapError { _ in .historyUnavailable }
            |> mapToSignal { result -> Signal<JerkgramBotInboxRecoveryResult, JerkgramBotInboxRecoveryError> in
                let next: JerkgramBotHistoryCursor
                let finished: Bool
                let candidates: [Api.Message]
                switch result {
                case let .difference(data):
                    (next, finished, candidates) = (JerkgramBotHistoryCursor(data.state), true, data.newMessages)
                case let .differenceSlice(data):
                    (next, finished, candidates) = (JerkgramBotHistoryCursor(data.intermediateState), false, data.newMessages)
                case let .differenceEmpty(data):
                    (next, finished, candidates) = (JerkgramBotHistoryCursor(pts: cursor.pts, qts: cursor.qts, date: data.date, seq: data.seq), true, [])
                case .differenceTooLong:
                    return .fail(.historyUnavailable)
                }
                guard candidates.count <= 256, cursor.accepts(next, final: finished) else { return .fail(.historyUnavailable) }
                let requested = Set(candidates.compactMap(self.botInboxMessage))
                return self.confirmJerkgramBotInboxPage(requested, progress: progress, next: next, finished: finished, id: id)
            }
        }
    }

    private func botInboxProgress(_ transaction: Transaction) -> JerkgramBotInboxProgress {
        if let stored = transaction.getPreferencesEntry(key: JerkgramBotInboxProgress.key)?.get(JerkgramBotInboxProgress.self), stored.belongs(to: self) { return stored }
        return JerkgramBotInboxProgress(account: self)
    }

    private func botInboxMessage(_ message: Api.Message) -> MessageId? {
        guard case let .message(data) = message, data.id > 0 else { return nil }
        let peer = data.peerId.peerId
        guard peer.namespace == Namespaces.Peer.CloudUser || peer.namespace == Namespaces.Peer.CloudGroup else { return nil }
        return StoreMessage(apiMessage: message, accountPeerId: self.peerId, peerIsForum: false).flatMap {
            if case let .Id(id) = $0.id { return id }
            return nil
        }
    }

    private func confirmJerkgramBotInboxPage(_ requested: Set<MessageId>, progress: JerkgramBotInboxProgress, next: JerkgramBotHistoryCursor, finished: Bool, id: UUID) -> Signal<JerkgramBotInboxRecoveryResult, JerkgramBotInboxRecoveryError> {
        typealias Page = (messages: [Api.Message], users: [Api.User], chats: [Api.Chat])
        guard self.jerkgramBotRecoveryId.with({ $0 }) == id, self.jerkgramPrivacy.snapshot != nil else { return .fail(.unavailable) }
        let sentAt = FetchedAnswerAge.now()
        let response: Signal<Page, JerkgramBotInboxRecoveryError>
        if requested.isEmpty {
            response = .single(([], [], []))
        } else {
            // Validate current server presence before re-inserting old updates.
            // Deleted/expired messages are absent from this fresh response.
            let ids = Set(requested.map(\.id)).sorted()
            response = self.network.request(Api.functions.messages.getMessages(id: ids.map { .inputMessageID(.init(id: $0)) }), automaticFloodWait: false)
            |> mapError { _ in .historyUnavailable }
            |> mapToSignal { value -> Signal<Page, JerkgramBotInboxRecoveryError> in
                guard case let .messages(data) = value, data.messages.count <= 256, data.users.count + data.chats.count <= 1024 else { return .fail(.historyUnavailable) }
                return .single((data.messages, data.users, data.chats))
            }
        }
        return response
        |> mapToSignal { page -> Signal<JerkgramBotInboxRecoveryResult, JerkgramBotInboxRecoveryError> in
            self.postbox.transaction { transaction -> JerkgramBotInboxRecoveryResult? in
                guard self.jerkgramBotRecoveryId.with({ $0 }) == id, self.jerkgramPrivacy.snapshot != nil,
                      !FetchedAnswerAge.isTooOldToStore(answeredAt: sentAt),
                      let state = transaction.getState() as? AuthorizedAccountState, state.peerId == self.peerId,
                      state.isTestingEnvironment == self.testingEnvironment, self.botInboxProgress(transaction) == progress else { return nil }
                var peers: [Peer] = page.users.map { TelegramUser(user: $0) }
                peers.append(contentsOf: page.chats.compactMap { parseTelegramGroupOrChannel(chat: $0) })
                transaction.updatePeersInternal(peers) { current, historical in current ?? historical }
                var seen = Set<MessageId>()
                let requestedIds = Array(requested)
                let removedContext = self.stateManager.messagesRemovedContext
                let removed = Set(removedContext.synchronouslyIsMessageDeletedInteractively(ids: requestedIds))
                    .union(removedContext.synchronouslyIsMessageDeletedRemotely(ids: requestedIds))
                let candidates = page.messages.compactMap { source -> StoreMessage? in
                    guard let messageId = self.botInboxMessage(source), requested.contains(messageId), seen.insert(messageId).inserted,
                          !transaction.messageExists(id: messageId), !removed.contains(messageId) else { return nil }
                    return StoreMessage(apiMessage: source, accountPeerId: self.peerId, peerIsForum: false)
                }
                let surviving = fetchedMessagesWithoutRecentDeletions(transaction: transaction, messages: candidates, logTag: "BotInbox", logPrefix: "history recovery")
                let confirmed = fetchedMessagesWithRecentEdits(transaction: transaction, messages: surviving, since: sentAt, logTag: "BotInbox", logPrefix: "history recovery").filter { message in
                    return !message.attributes.contains(where: { $0 is AutoremoveTimeoutMessageAttribute || $0 is AutoclearTimeoutMessageAttribute })
                }
                _ = transaction.addMessages(confirmed, location: .Random)
                includeJerkgramBotInboxPeers(transaction: transaction, owner: self.peerId, messages: confirmed)
                var updated = progress
                updated.cursor = next
                updated.finished = finished
                transaction.updatePreferencesEntry(key: JerkgramBotInboxProgress.key, { _ in PreferencesEntry(updated) })
                return JerkgramBotInboxRecoveryResult(inserted: confirmed.count, finished: finished)
            }
            |> castError(JerkgramBotInboxRecoveryError.self)
            |> mapToSignal { result in
                guard let result else { return .fail(.unavailable) }
                return .single(result)
            }
        }
    }
}

func includeJerkgramBotInboxPeers(transaction: Transaction, owner: PeerId, messages: [StoreMessage]) {
    var visited = Set<PeerId>()
    for message in messages where message.id.peerId != owner {
        guard case let .Id(id) = message.id, id.namespace == Namespaces.Message.Cloud,
              visited.insert(id.peerId).inserted, let peer = transaction.getPeer(id.peerId),
              !shouldExcludePeerFromChatList(transaction: transaction, peerId: id.peerId, peer: peer),
              case .notIncluded = transaction.getPeerChatListInclusion(id.peerId) else { continue }
        transaction.updatePeerChatListInclusion(id.peerId, inclusion: .ifHasMessagesOrOneOf(groupId: .root, pinningIndex: nil, minTimestamp: nil))
    }
}
