import Foundation

// macOS Foundation only. No TextKit, chat model conversion, layout or input method.
@main
struct EchoCost {
    @inline(never)
    static func sample(_ operation: () -> Int) -> UInt64 {
        let start = DispatchTime.now().uptimeNanoseconds
        var count = 0
        for _ in 0..<200 {
            count += autoreleasepool(invoking: operation)
        }
        let elapsed = DispatchTime.now().uptimeNanoseconds - start
        precondition(count == 200)
        return elapsed / 200
    }

    static func main() {
        typealias Echo = ComposerInputEcho<Int>
        let editor = NSObject(), theme = NSObject()
        let rendering = Echo.Rendering(theme: ObjectIdentifier(theme), fontSize: 17, spoilersRevealed: false, fullTranslucency: true, availableEmojis: [])
        for length in [64, 4096] {
            let text = String(repeating: "a🙂b", count: length / 4)
            let selection = NSRange(location: length, length: 0)
            let storage = NSMutableAttributedString(string: text)
            for position in stride(from: 0, to: length, by: 32) {
                storage.addAttribute(NSAttributedString.Key("test"), value: 1, range: NSRange(location: position, length: 16))
            }
            func observe() -> Echo {
                Echo(editor: editor, value: 1, selection: selection, rendering: rendering, display: storage)
            }
            let saved = observe()
            var sink: Echo?
            let cases: [(String, () -> Int)] = [
                ("control", { storage.length == length ? 1 : 0 }),
                ("observe", { sink = observe(); return sink == nil ? 0 : 1 }),
                ("match", {
                    saved.matches(editor: editor, value: 1, selection: selection, rendering: rendering, marked: false, liveSelection: selection, liveText: storage.string, display: storage, literal: text, liveValue: 1) ? 1 : 0
                })
            ]
            for (name, operation) in cases {
                _ = sample(operation)
                let median = (0..<9).map { _ in sample(operation) }.sorted()[4]
                print("ECHO_MACOS utf16=\(length) case=\(name) median_ns=\(median)")
            }
            withExtendedLifetime(sink) {}
        }
    }
}
