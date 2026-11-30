struct JerkgramBotHistoryCursor: Codable, Equatable {
    let pts: Int32
    let qts: Int32
    let date: Int32
    let seq: Int32

    static let start = Self(pts: 1, qts: 0, date: 1, seq: 0)

    func accepts(_ next: Self, final: Bool) -> Bool {
        guard next.pts >= self.pts, next.qts >= self.qts, next.date >= self.date, next.seq >= self.seq else { return false }
        return final || next.pts > self.pts || next.qts > self.qts || next.date > self.date
    }
}
