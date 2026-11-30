public enum JerkgramDownloadBoostMode: String, CaseIterable, Codable {
    case off
    case medium
    case maximum
}

struct JerkgramDownloadBoostPolicy: Equatable {
    let partSize: Int64
    let adaptiveLargePartSize: Int64

    // Keep the native concurrency window and congestion control. Larger eligible
    // parts reduce request overhead without adding parallel work.
    static func select(mode: JerkgramDownloadBoostMode, size: Int64?, isStory: Bool, encrypted: Bool, lowPower: Bool) -> Self {
        let stock = Self(partSize: isStory ? 512 * 1024 : 128 * 1024, adaptiveLargePartSize: 512 * 1024)
        guard !encrypted, !lowPower, let size, size > 1_048_576 else { return stock }
        switch mode {
        case .off:
            return stock
        case .medium:
            return Self(partSize: 512 * 1024, adaptiveLargePartSize: 512 * 1024)
        case .maximum:
            return Self(partSize: 1024 * 1024, adaptiveLargePartSize: 1024 * 1024)
        }
    }

    static func effective(_ stored: JerkgramDownloadBoostMode, localPremium: Bool) -> JerkgramDownloadBoostMode {
        return localPremium ? stored : .off
    }
}
