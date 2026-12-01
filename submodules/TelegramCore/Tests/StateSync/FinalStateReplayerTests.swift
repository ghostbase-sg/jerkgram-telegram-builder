import Foundation
import XCTest
import SwiftSignalKit
import Postbox
@testable import TelegramCore

/// `FinalStateReplayer.applyReplay` (state-sync seam 5), the one way a final state is replayed, driven directly over
/// the harness's Postbox without a state manager. An applied replay records the messages it deleted in the
/// `MessagesRemovedContext` it was given, inside its own transaction; a replay that `ReplayPolicy.verifiesTransaction`
/// refuses writes nothing and records nothing, and the channel reset's policy replays the same state unverified.
final class FinalStateReplayerTests: StateSyncTestCase {
    private func makeReplayer(_ messagesRemovedContext: MessagesRemovedContext) -> FinalStateReplayer {
        return FinalStateReplayer(accountManager: self.fixture.accountManager, postbox: self.fixture.postbox, accountPeerId: StateSyncFixture.accountPeerId, encryptionProvider: UnusedEncryptionProvider(), auxiliaryMethods: StateSyncFixture.makeAuxiliaryMethods(), messagesRemovedContext: messagesRemovedContext)
    }

    /// A final state built over a snapshot whose account state is `snapshot`: it deletes `id` and moves the account
    /// state to the next pts.
    private func finalState(snapshot: AuthorizedAccountState.State, deleting id: MessageId) -> AccountFinalState {
        let initialState = AccountInitialState(state: snapshot, peerIds: Set(), peerIdsRequiringLocalChatState: Set(), channelStates: [:], peerChatInfos: [:], locallyGeneratedMessageTimestamps: [:], channelsToPollExplicitely: Set())
        var state = AccountMutableState(initialState: initialState, initialPeers: [:], initialReferencedReplyMessageIds: ReferencedReplyMessageIds(), initialReferencedGeneralMessageIds: Set(), initialStoredMessages: Set(), initialStoredStories: [:], initialReadInboxMaxIds: [:], storedMessagesByPeerIdAndTimestamp: [:], initialSentScheduledMessageIds: Set())
        state.deleteMessages([id])
        state.updateState(AuthorizedAccountState.State(pts: snapshot.pts + 1, qts: snapshot.qts, date: snapshot.date, seq: snapshot.seq))
        return AccountFinalState(state: state, shouldPoll: false, incomplete: false, discard: false)
    }

    func testAnAppliedReplayRecordsWhatItDeleted() {
        self.fixture.seedAccount(state: self.state(pts: 100))
        let channel = self.seedChannel(300, pts: 50, storedMessageId: 10)
        let deletedId = self.messageId(channel, 10)
        let removed = MessagesRemovedContext()
        let replayer = self.makeReplayer(removed)
        let finalState = self.finalState(snapshot: self.state(pts: 100), deleting: deletedId)

        let deletedIds = self.fixture.transaction { transaction -> [DeletedMessageId]? in
            return replayer.applyReplay(finalState, policy: .verified, removePossiblyDeliveredMessagesUniqueIds: [:], transaction: transaction)?.deletedMessageIds
        } ?? nil

        XCTAssertEqual(deletedIds, [DeletedMessageId.messageId(deletedId)])
        XCTAssertNil(self.fixture.message(deletedId))
        XCTAssertEqual(self.fixture.accountState()?.state?.pts, 101)
        XCTAssertEqual(removed.synchronouslyIsMessageDeletedRemotely(ids: [deletedId]), [deletedId])
        XCTAssertEqual(removed.synchronouslyIsMessageDeletedInteractively(ids: [deletedId]), [deletedId])
    }

    func testCaptureWritesAlongsideNativeDeletionAndReplayDoesNotDuplicate() {
        self.fixture.seedAccount(state: self.state(pts: 100))
        let channel = self.seedChannel(300, pts: 50, storedMessageId: 10)
        let deletedId = self.messageId(channel, 10)
        var replayer = self.makeReplayer(MessagesRemovedContext())
        replayer.jerkgramPrivacy = JerkgramAccountPrivacy(settings: JerkgramPrivacySettings())
        let finalState = self.finalState(snapshot: self.state(pts: 100), deleting: deletedId)

        _ = self.fixture.transaction { transaction in
            return replayer.applyReplay(finalState, policy: .verified, removePossiblyDeliveredMessagesUniqueIds: [:], transaction: transaction) != nil
        }
        XCTAssertNil(self.fixture.message(deletedId))
        XCTAssertEqual(self.fixture.accountState()?.state?.pts, 101)
        _ = self.fixture.transaction { transaction in
            return replayer.applyReplay(finalState, policy: .unverifiedChannelReset, removePossiblyDeliveredMessagesUniqueIds: [:], transaction: transaction) != nil
        }
        let records = self.fixture.transaction { transaction in
            return JerkgramArchivePostbox.page(transaction, peer: deletedId.peerId.toInt64(), kind: .deletion, thread: nil, retention: .forever, before: nil).records
        }
        XCTAssertEqual(records?.count, 1)
        XCTAssertEqual(records?.first?.id, deletedId.id)
        XCTAssertNil(records?.first?.media)
    }

    func testArchivePagesRetainMoreThanOnePageAndStayInPeerScope() {
        self.fixture.seedAccount(state: self.state(pts: 100))
        let peer = self.seedChannel(300, pts: 50, storedMessageId: nil)
        let other = self.seedChannel(301, pts: 50, storedMessageId: nil)
        let records = self.fixture.transaction { transaction -> ([Int32], [Int32], [Int32]) in
            for index in 1 ... 130 {
                let record = JerkgramArchivedMessage(namespace: Namespaces.Message.Cloud, id: Int32(index), thread: nil, sender: nil, kind: .deletion,
                    timestamp: 1, revision: nil, text: "cached", media: nil)
                _ = JerkgramArchivePostbox.insert(transaction, peer: peer.toInt64(), record: record)
                if index == 1 { _ = JerkgramArchivePostbox.insert(transaction, peer: other.toInt64(), record: record) }
            }
            let first = JerkgramArchivePostbox.page(transaction, peer: peer.toInt64(), kind: .deletion, thread: nil, retention: .forever, before: nil)
            let second = JerkgramArchivePostbox.page(transaction, peer: peer.toInt64(), kind: .deletion, thread: nil, retention: .forever, before: first.next)
            let third = JerkgramArchivePostbox.page(transaction, peer: peer.toInt64(), kind: .deletion, thread: nil, retention: .forever, before: second.next)
            let otherPage = JerkgramArchivePostbox.page(transaction, peer: other.toInt64(), kind: .deletion, thread: nil, retention: .forever, before: nil)
            return (first.records.map(\.id), (second.records + third.records).map(\.id), otherPage.records.map(\.id))
        }
        XCTAssertEqual(records?.0, Array((67 ... 130).reversed()).map(Int32.init))
        XCTAssertEqual(records?.1, Array((1 ... 66).reversed()).map(Int32.init))
        XCTAssertEqual(records?.2, [1])
    }

    func testArchiveWindowPagesWithinIdBoundsAndThread() {
        self.fixture.seedAccount(state: self.state(pts: 100))
        let peer = self.seedChannel(300, pts: 50, storedMessageId: nil)
        let records = self.fixture.transaction { transaction -> [Int32] in
            for index in 1 ... 150 {
                let record = JerkgramArchivedMessage(namespace: Namespaces.Message.Cloud, id: Int32(index), thread: index % 2 == 0 ? 11 : 12, sender: nil, kind: .deletion,
                    timestamp: JerkgramArchivePostbox.now(), revision: nil, text: "cached", media: nil)
                _ = JerkgramArchivePostbox.insert(transaction, peer: peer.toInt64(), record: record)
            }
            let first = JerkgramArchivePostbox.deletionWindowPage(transaction, peer: peer.toInt64(), thread: 11, window: 10 ... 80, before: nil)
            let second = first.next.map {
                JerkgramArchivePostbox.deletionWindowPage(transaction, peer: peer.toInt64(), thread: 11, window: 10 ... 80, before: $0).records
            } ?? []
            return (first.records + second).map(\.id)
        }
        XCTAssertEqual(records, Array(stride(from: Int32(80), through: Int32(10), by: -2)))
    }

    func testAVerifiedReplayOfAStaleStateIsRefusedAndTheChannelResetPolicyReplaysIt() {
        self.fixture.seedAccount(state: self.state(pts: 105))
        let channel = self.seedChannel(300, pts: 50, storedMessageId: 10)
        let deletedId = self.messageId(channel, 10)
        let removed = MessagesRemovedContext()
        let replayer = self.makeReplayer(removed)
        // Built over pts 100; the stored account state has moved on to 105 since.
        let finalState = self.finalState(snapshot: self.state(pts: 100), deleting: deletedId)

        let refused = self.fixture.transaction { transaction -> Bool in
            return replayer.applyReplay(finalState, policy: .verified, removePossiblyDeliveredMessagesUniqueIds: [:], transaction: transaction) == nil
        }
        XCTAssertEqual(refused, true)
        XCTAssertNotNil(self.fixture.message(deletedId))
        XCTAssertEqual(self.fixture.accountState()?.state?.pts, 105)
        XCTAssertEqual(removed.synchronouslyIsMessageDeletedRemotely(ids: [deletedId]), [])
        XCTAssertEqual(removed.synchronouslyIsMessageDeletedInteractively(ids: [deletedId]), [])

        let deletedIds = self.fixture.transaction { transaction -> [DeletedMessageId]? in
            return replayer.applyReplay(finalState, policy: .unverifiedChannelReset, removePossiblyDeliveredMessagesUniqueIds: [:], transaction: transaction)?.deletedMessageIds
        } ?? nil
        XCTAssertEqual(deletedIds, [DeletedMessageId.messageId(deletedId)])
        XCTAssertNil(self.fixture.message(deletedId))
        XCTAssertEqual(removed.synchronouslyIsMessageDeletedRemotely(ids: [deletedId]), [deletedId])
    }
}
