/// Root-local presentation state. Each new activation starts with an empty value.
struct JerkgramMemoryDisplay {
    private var previousMB: Int?
    private var previousTime: Double?

    mutating func update(bytes: Int, time: Double) -> String? {
        // Allow a little jitter in the existing half-second app timer.
        if let previousTime = self.previousTime, time - previousTime < 0.95 {
            return nil
        }
        self.previousTime = time
        let mb = bytes > 0 ? bytes / 1_048_576 + (bytes % 1_048_576 >= 524_288 ? 1 : 0) : -1
        guard self.previousMB != mb else { return nil }
        self.previousMB = mb
        return mb < 0 ? "RAM —" : "RAM \(mb) MB"
    }
}
