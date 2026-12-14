// Injected only into a disposable macOS swift_test. No application target imports this file.
import CryptoKit

private enum ResourceReceipt {
    @available(macOS 10.15, *)
    private static func digest(_ data: Data) -> String {
        return SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    private static func record(_ path: String, _ input: String, _ decoded: String) {
        guard let run = ProcessInfo.processInfo.environment["JG_MODEL_RUN"] else {
            XCTFail("Missing model invocation")
            return
        }
        let line = "JG_MODEL_RESOURCE \(run) \(path) \(input) \(decoded)\n"
        FileHandle.standardOutput.write(Data(line.utf8))
    }

    static func clip(_ name: String, data: Data) {
        if #available(macOS 10.15, *) {
            self.record("submodules/TelegramUI/Components/Chat/ChatInputDictationEngine/Tests/Clips/" + name, self.digest(data), "-")
        } else {
            XCTFail("Missing model digest support")
        }
    }

    static func unpack(_ path: String, source: URL, destination: URL) throws {
        if #available(macOS 10.15, *) {
            let input = self.digest(try Data(contentsOf: source, options: .mappedIfSafe))
            try Gunzip.decompress(source, to: destination)
            let output = self.digest(try Data(contentsOf: destination, options: .mappedIfSafe))
            self.record(path, input, output)
        } else {
            XCTFail("Missing model digest support")
        }
    }
}
