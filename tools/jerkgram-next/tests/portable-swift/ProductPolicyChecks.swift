import Foundation

func runProductPolicyChecks() {
    precondition(JerkgramVisualAmount.parse(" 1\u{00a0}234,125 ") == JerkgramVisualAmount(whole: 1234, nanos: 125_000_000))
    precondition(JerkgramVisualAmount.parse("-5") == nil)
    precondition(JerkgramVisualAmount.parse("12.34.56") == nil)
    precondition(JerkgramVisualAmount.parse("9223372036.854775808")?.gramNanos == nil)
    precondition(JerkgramVisualAmount.parse("9223372036.854775807")?.gramNanos == Int64.max)
    precondition(JerkgramVisualAmount.parse(".03")?.canonical == "0.03")
    precondition(JerkgramVisualAmount.parse("1.0000000019")?.canonical == "1.000000001")
    precondition(JerkgramTranslationRoute.choose(master: true, enhanced: true, onDevice: true, localHost: false, source: "en") == .unavailable)
    precondition(JerkgramTranslationRoute.choose(master: true, enhanced: true, onDevice: true, localHost: true, source: "und") == .unavailable)
    precondition(JerkgramTranslationRoute.choose(master: true, enhanced: true, onDevice: true, localHost: true, source: "en") == .local)
    precondition(JerkgramTranslationRoute.choose(master: true, enhanced: true, onDevice: false, localHost: true, source: "en") == .enhancedCloud)
    precondition(JerkgramTranslationRoute.choose(master: false, enhanced: true, onDevice: true, localHost: true, source: "en") == .native)
    precondition(JerkgramFolderOrder.effective(native: [0, 2, 3, 4], saved: [3, 2, 3, 0, 99], allowed: [2, 3], active: true) == [3, 2, 0, 4])
    precondition(JerkgramFolderOrder.server(native: [0, 2, 3, 4], accepted: [3, 0, 2]) == [0, 3, 2, 4])
    precondition(JerkgramFolderOrder.server(native: [2, 3, 4], accepted: [3, 0, 2]) == [3, 2, 4])
    precondition(JerkgramFolderOrder.effective(native: [0, 2, 3], saved: [4, 2, 0], allowed: [2, 3], active: true) == [0, 2, 3])
    precondition(JerkgramFolderOrder.proposalIsCurrent(enabled: true, premium: false, generation: 4, proposedGeneration: 4))
    precondition(!JerkgramFolderOrder.proposalIsCurrent(enabled: true, premium: false, generation: 5, proposedGeneration: 4))
    precondition(!JerkgramFolderOrder.proposalIsCurrent(enabled: true, premium: true, generation: 4, proposedGeneration: 4))
    precondition(JerkgramFolderOrder.pruned(saved: [3, 2, 0], old: [0, 2, 3], new: [0, 2, 4]) == [0, 2])
    precondition(LocalSavedTagInput.normalizedName("  Cafe\u{0301}  ") == "Café")
    precondition(LocalSavedTagInput.normalizedName("\u{200b}") == nil)
    precondition(LocalSavedTagInput.normalizedName("A\u{0000}B") == nil)
    precondition(LocalSavedTagInput.normalizedName(String(repeating: "a", count: 65)) == nil)
    precondition(LocalSavedTagInput.identifier("00112233-4455-6677-8899-aabbccddeeff") != nil)
    precondition(LocalSavedTagInput.identifier("00112233-4455-6677-8899-AABBCCDDEEFF") == nil)
    let owner = Int64(61)
    let prefix = "jerkgram.account.\(owner).setting.jerkgram."
    let stored = [prefix + "LocalPremium.Enabled": true, prefix + "LocalPremium.SavedTags": false]
    var main = JerkgramPrivacySettings()
    main.importLegacyProductSettings(peerId: owner, isTesting: false) { stored[$0] }
    var other = JerkgramPrivacySettings()
    other.importLegacyProductSettings(peerId: owner + 1, isTesting: false) { stored[$0] }
    var testing = JerkgramPrivacySettings()
    testing.importLegacyProductSettings(peerId: owner, isTesting: true) { stored[$0] }
    precondition(main[.localPremium] && !main[.savedTags])
    precondition(!other[.localPremium] && other[.savedTags])
    precondition(!testing[.localPremium] && testing[.savedTags])
    print("Visual currencies, translation routes, folder order, tag identifiers and legacy ownership: 29 checks passed")
}
