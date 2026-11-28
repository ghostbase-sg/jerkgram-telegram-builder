// Platform-neutral policy. Postbox integration lives in the settings adapter.
struct JerkgramSponsoredContentSettings: Codable, Equatable {
    static let defaults = Self(hideSponsoredContent: false)

    let hideSponsoredContent: Bool

    func includes(isSponsored: Bool) -> Bool {
        return !self.hideSponsoredContent || !isSponsored
    }
}
