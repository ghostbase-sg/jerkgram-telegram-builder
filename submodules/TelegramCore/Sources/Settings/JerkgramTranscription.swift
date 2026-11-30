import Foundation

enum JerkgramTranscription {
    // Match overlapping graphemes in linear time. Corrections can replace a
    // completed transcript, and a new request never inherits an old ID.
    static func text(previous: String, incoming: String, sameRequest: Bool, isPending: Bool) -> String {
        guard sameRequest, isPending else { return incoming }
        let previous = previous.trimmingCharacters(in: .whitespacesAndNewlines)
        let incoming = incoming.trimmingCharacters(in: .whitespacesAndNewlines)
        if previous.isEmpty || incoming.hasPrefix(previous) { return incoming }
        if incoming.isEmpty || previous.hasPrefix(incoming) { return previous }

        let pattern = Array(incoming)
        var prefix = Array(repeating: 0, count: pattern.count)
        for index in 1 ..< pattern.count {
            var matched = prefix[index - 1]
            while matched > 0 && pattern[index] != pattern[matched] { matched = prefix[matched - 1] }
            if pattern[index] == pattern[matched] { matched += 1 }
            prefix[index] = matched
        }
        var matched = 0
        for character in previous.suffix(pattern.count) {
            while matched > 0 && (matched == pattern.count || character != pattern[matched]) { matched = prefix[matched - 1] }
            if character == pattern[matched] { matched += 1 }
        }
        if matched == pattern.count { return previous }
        let rest = String(pattern.dropFirst(matched))
        let needsSpace = matched == 0 && rest.first?.isPunctuation == false
        return previous + (needsSpace ? " " : "") + rest
    }
}
