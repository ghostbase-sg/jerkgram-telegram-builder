import Foundation

@main
struct UpdateMetadataChecks {
    static func main() {
        let url = URL(string: "https://example.test/notes")!
        let maximum = JerkgramUpdateMetadataBuffer.maximumBytes
        for rejected in ["http://example.test/", "https://user@example.test/", "https://example.test:0/", "file:///tmp/notes", "/relative"] {
            precondition(!JerkgramUpdateMetadata.allows(URL(string: rejected)!))
        }
        var body = JerkgramUpdateMetadataBuffer()
        precondition(body.accept(status: 200, url: url, expectedBytes: -1))
        precondition(body.append(Data(repeating: 1, count: maximum)))
        precondition(body.result?.count == maximum)
        precondition(!body.append(Data([0])) && body.result == nil)
        for (status, size) in [(200, maximum + 1), (301, 1), (404, 1)] {
            var invalid = JerkgramUpdateMetadataBuffer()
            precondition(!invalid.accept(status: status, url: url, expectedBytes: Int64(size)))
            precondition(!invalid.append(Data([1])) && invalid.result == nil)
        }
        let payload = Data(#"{"version":"204","url":"https://example.test/notes"}"#.utf8)
        precondition(JerkgramUpdateMetadata.releaseNotes(data: payload, current: 203) == url)
        precondition(JerkgramUpdateMetadata.releaseNotes(data: payload, current: 204) == nil)
        for invalid in ["{}", "[]", "invalid", #"{"version":"205","url":"http://example.test/notes"}"#] {
            precondition(JerkgramUpdateMetadata.releaseNotes(data: Data(invalid.utf8), current: 203) == nil)
        }
        // Use an invalid scheme so the worker can never make a network request.
        let invalidURL = URL(string: "file:///unused")!
        let done = DispatchSemaphore(value: 0)
        let request = JerkgramUpdateMetadataDownload(url: invalidURL) { data in
            precondition(data == nil)
            done.signal()
        }
        DispatchQueue.concurrentPerform(iterations: 100) { _ in request.start() }
        precondition(done.wait(timeout: .now() + 5) == .success)
        request.cancel()
        request.start()
        let cancelled = JerkgramUpdateMetadataDownload(url: invalidURL) { _ in
            preconditionFailure("cancelled request completed")
        }
        cancelled.cancel()
        cancelled.start()
        precondition(done.wait(timeout: .now() + 0.05) == .timedOut)
        print("PASS update metadata byte bounds, links, version comparison and single completion")
    }
}
