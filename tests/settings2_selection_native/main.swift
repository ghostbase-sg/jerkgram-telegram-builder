// The runner prepends the actual production OptionSet and policy helper.
// These fixtures exercise independent leaves and intersection, not a Python port.
func expect(_ actual: ChatAvailableMessageActionOptions, _ expected: ChatAvailableMessageActionOptions, _ name: String) {
    precondition(actual == expected, name)
}
let both: ChatAvailableMessageActionOptions = [.forward, .selectionExternalShare]
for enabled in [false, true] {
    for forward in [false, true] {
        for save in [false, true] {
            for overridable in [false, true] {
                expect(jerkgramSelectionActions(isCopyProtected: false, canOverrideProtection: overridable, enabled: enabled, allowForward: forward, allowSave: save), both, "ordinary content stays available")
                expect(jerkgramSelectionActions(isCopyProtected: true, canOverrideProtection: false, enabled: enabled, allowForward: forward, allowSave: save), [], "secret/paid/timed protection cannot be overridden")
            }
        }
    }
}
let cases: [(Bool, Bool, Bool, ChatAvailableMessageActionOptions)] = [
    (false, false, false, []), (false, false, true, []),
    (false, true, false, []), (false, true, true, []),
    (true, false, false, []), (true, false, true, [.selectionExternalShare]),
    (true, true, false, [.forward]), (true, true, true, [.forward, .selectionExternalShare])
]
for (enabled, forward, save, expected) in cases {
    let permitted = jerkgramSelectionActions(isCopyProtected: true, canOverrideProtection: true, enabled: enabled, allowForward: forward, allowSave: save)
    expect(permitted, expected, "protected single message independent leaf matrix")
    var ordinaryPlusProtected = both
    ordinaryPlusProtected.formIntersection(permitted)
    expect(ordinaryPlusProtected, expected, "mixed selected messages retain intersection")
    var albumAndOffscreen = permitted
    for _ in 0..<64 { albumAndOffscreen.formIntersection(permitted) }
    expect(albumAndOffscreen, expected, "multiple IDs preserve the same policy")
    albumAndOffscreen.formIntersection([])
    expect(albumAndOffscreen, [], "one ineligible or unavailable ID denies the selection")
}
print("PASS actual production selection helper: ordinary/protected/independent leaves/mixed selection/intersection")
