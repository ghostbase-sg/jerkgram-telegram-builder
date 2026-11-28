// The runner prepends the actual Foundation-only production projection helper.
let keys = ["read", "typing", "recording", "uploading", "sticker", "game", "emoji", "presence", "scheduled"]
for mask in 0..<512 {
    let configured = Dictionary(uniqueKeysWithValues: keys.enumerated().map { entry in (entry.element, mask & (1 << entry.offset) != 0) })
    let off = JerkgramGhostCompatibilityProjection.values(masterEnabled: false, configured: configured)
    precondition(off.count == 9 && off.values.allSatisfy { !$0 }, "Every compatibility value is false while disabled")
    let on = JerkgramGhostCompatibilityProjection.values(masterEnabled: true, configured: configured)
    precondition(on == configured, "Master preserves and restores all raw child choices")
    precondition(configured["scheduled"] == (mask & 256 != 0), "Projection must not mutate raw scheduled choice")
    precondition(off["presence"] == false && off["scheduled"] == false, "Global compatibility flags are also master-gated")
}
precondition(JerkgramGhostCompatibilityProjection.values(masterEnabled: true, configured: [:]).isEmpty)
print("PASS actual production Ghost projection helper: all 512 nine-child combinations, OFF/ON preservation, presence and scheduled")
