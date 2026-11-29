import XCTest
@testable import Postbox

final class LocalSavedTagsTests: XCTestCase {
    func testMembershipPagingDeletionAndIsolation() throws {
        let fixture = PostboxFixture(name: "LocalSavedTagsTests")
        defer { fixture.close() }
        let owner = PeerId(namespace: PeerId.Namespace._internalFromInt32Value(0), id: PeerId.Id._internalFromInt64Value(100))
        let other = PeerId(namespace: PeerId.Namespace._internalFromInt32Value(0), id: PeerId.Id._internalFromInt64Value(101))
        let rows = (1 ... 3).map { id in
            LocalSavedTagMessage(id: MessageId(peerId: owner, namespace: 0, id: Int32(id)), timestamp: 7, threadId: nil)
        }

        let creation = try XCTUnwrap(fixture.transaction { $0.createLocalSavedTag(selfPeerId: owner, name: " Reviewed ") })
        let tag = try creation.get()
        XCTAssertEqual(tag.name, "Reviewed")
        XCTAssertThrowsError(try XCTUnwrap(fixture.transaction { $0.localSavedTagsCatalogue(selfPeerId: other) }).get()) {
            XCTAssertEqual($0 as? LocalSavedTagsError, .wrongAccount)
        }
        let firstWrite = try XCTUnwrap(fixture.transaction { $0.setLocalSavedTag(selfPeerId: owner, tagId: tag.id, messages: rows, assigned: true) }).get()
        let replay = try XCTUnwrap(fixture.transaction { $0.setLocalSavedTag(selfPeerId: owner, tagId: tag.id, messages: rows, assigned: true) }).get()
        XCTAssertEqual(firstWrite, replay)

        let firstPage = try XCTUnwrap(fixture.transaction { $0.localSavedTagsPage(selfPeerId: owner, tagId: tag.id, cursor: nil, direction: .earlier, limit: 2) }).get()
        XCTAssertEqual(firstPage.messages.map { $0.id.id }, [3, 2])
        let cursor = try XCTUnwrap(firstPage.earlier)
        let secondPage = try XCTUnwrap(fixture.transaction { $0.localSavedTagsPage(selfPeerId: owner, tagId: tag.id, cursor: cursor, direction: .earlier, limit: 2) }).get()
        XCTAssertEqual(secondPage.messages.map { $0.id.id }, [1])

        _ = try XCTUnwrap(fixture.transaction { $0.removeLocalSavedTagsMessages(selfPeerId: owner, ids: [rows[1].id]) }).get()
        let current = try XCTUnwrap(fixture.transaction { $0.localSavedTagsPage(selfPeerId: owner, tagId: tag.id, cursor: nil, direction: .earlier, limit: 3) }).get()
        XCTAssertEqual(current.messages.map { $0.id.id }, [3, 1])
        XCTAssertGreaterThan(current.revision, firstPage.revision)
    }
}
