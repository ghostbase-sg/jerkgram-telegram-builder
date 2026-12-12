
// Appended only to the disposable Linux test copy, in the same file as the private queue.
extension WinterPreferences {
    func testIO(_ action: @escaping @Sendable () -> Void) {
        self.io.async(execute: action)
    }
}
