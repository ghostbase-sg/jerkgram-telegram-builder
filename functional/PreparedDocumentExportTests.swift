import Foundation
import XCTest
@testable import LegacyMediaPickerUI

final class PreparedDocumentExportTests: XCTestCase {
    private let manager = FileManager.default
    private let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
    private let bytes = Data([1, 2, 3, 4])
    private var released = 0

    private func directory() throws -> URL {
        let url = root.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try manager.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    override func tearDownWithError() throws {
        if manager.fileExists(atPath: root.path) {
            try manager.removeItem(at: root)
        }
    }

    private func prepare(_ source: URL, in staging: URL, name: String? = "Artist – Title", ext: String = "m4a") -> PreparedDocumentExport? {
        return PreparedDocumentExport(directory: staging, fileExtension: ext, expectedSize: Int64(bytes.count), releaseDirectory: {
            self.released += 1
            do {
                try self.manager.removeItem(at: staging)
            } catch {
                XCTFail("Could not release staging directory: \(error)")
            }
        }, write: { staged in
            return (try? self.manager.copyItem(at: source, to: staged)) != nil
        }, suggestedName: { staged in
            XCTAssertEqual(try? Data(contentsOf: staged), self.bytes)
            return name
        })
    }

    func testCopyOutSurvivesSourceRemovalAndCleanupWaitsForFinalOwner() throws {
        let source = try directory().appendingPathComponent("original")
        try bytes.write(to: source)
        let staging = try directory()
        var host = prepare(source, in: staging)
        var picker = host
        host = nil
        try manager.removeItem(at: source)
        let url = try XCTUnwrap(picker?.url)
        XCTAssertEqual(url.lastPathComponent, "Artist – Title.m4a")
        let destination = root.appendingPathComponent("destination")
        try manager.copyItem(at: url, to: destination)
        withExtendedLifetime(picker) { XCTAssertEqual(released, 0) }
        picker = nil
        XCTAssertEqual(released, 1)
        XCTAssertFalse(manager.fileExists(atPath: staging.path))
        XCTAssertEqual(try Data(contentsOf: destination), bytes)
    }

    func testIndependentCancellationAndSameNameDoNotDamageCache() throws {
        let cache = try directory()
        let source = cache.appendingPathComponent("original")
        let sibling = cache.appendingPathComponent("Artist – Title.m4a")
        try bytes.write(to: source)
        try Data([42]).write(to: sibling)
        var first = prepare(source, in: try directory())
        let second = try XCTUnwrap(prepare(source, in: try directory()))
        let firstURL = try XCTUnwrap(first?.url)
        XCTAssertNotEqual(firstURL, second.url)
        first = nil
        XCTAssertEqual(released, 1)
        XCTAssertFalse(manager.fileExists(atPath: firstURL.path))
        XCTAssertEqual(try Data(contentsOf: second.url), bytes)
        XCTAssertEqual(try Data(contentsOf: source), bytes)
        XCTAssertEqual(try Data(contentsOf: sibling), Data([42]))
    }

    func testInvalidSourcesAndStagingFailureReleaseExactlyOnce() throws {
        let cache = try directory()
        let source = cache.appendingPathComponent("original")
        try bytes.write(to: source)
        let empty = cache.appendingPathComponent("empty")
        try Data().write(to: empty)
        let link = cache.appendingPathComponent("link")
        try manager.createSymbolicLink(at: link, withDestinationURL: source)
        let truncated = cache.appendingPathComponent("truncated")
        try Data([1]).write(to: truncated)
        let invalid = [cache, empty, link, truncated, cache.appendingPathComponent("missing")]
        for url in invalid {
            let staging = try directory()
            XCTAssertNil(prepare(url, in: staging))
            XCTAssertFalse(manager.fileExists(atPath: staging.path))
        }
        let collision = try directory()
        try Data([7]).write(to: collision.appendingPathComponent("audio.m4a"))
        XCTAssertNil(prepare(source, in: collision))
        XCTAssertEqual(released, invalid.count + 1)
        XCTAssertEqual(try Data(contentsOf: source), bytes)
    }

    func testUnsafeMetadataFallsBackToAContainedFile() throws {
        let source = try directory().appendingPathComponent("original")
        try bytes.write(to: source)
        for name in ["", "../escape", "..", "/", "a\\b", ".hidden", "a\0b", String(repeating: "я", count: 128)] {
            let staging = try directory()
            let export = try XCTUnwrap(prepare(source, in: staging, name: name, ext: "../bad"))
            XCTAssertEqual(export.url.path, staging.appendingPathComponent("audio.mp3").path)
            XCTAssertEqual(try Data(contentsOf: export.url), bytes)
        }
    }
}
