"""Static wiring checks for the sponsored content reconstruction."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CORE = ROOT / "submodules/TelegramCore/Sources"
UI = ROOT / "submodules/SettingsUI/Sources/Data and Storage/DataAndStorageSettingsController.swift"


class SponsoredIntegrationTests(unittest.TestCase):
    def test_setting_belongs_to_authorized_host_account(self):
        path = CORE / "Settings/JerkgramSponsoredContentSettings.swift"
        self.assertTrue(path.is_file())
        code = path.read_text()
        self.assertIn("guard !account.supplementary", code)
        self.assertIn("account.postbox.transaction", code)
        self.assertIn("state.peerId == account.peerId", code)
        self.assertIn("state.isTestingEnvironment == account.testingEnvironment", code)
        self.assertNotIn("UserDefaults", code)
        self.assertNotIn("NotificationCenter", code)

    def test_history_visibility_uses_the_account_signal(self):
        code = (CORE / "TelegramEngine/Messages/AdMessages.swift").read_text()
        self.assertIn("self.account.jerkgramPrivacy.sponsoredSignal", code)
        self.assertIn("$0.adAttribute?.messageType != .sponsored", code)
        self.assertIn("impl.visibleState.start", code)
        self.assertIn("CachedState.setCached", code)

    def test_paid_search_can_avoid_the_request(self):
        code = (CORE / "TelegramEngine/Peers/AdPeers.swift").read_text()
        guard = code.index("guard !account.jerkgramPrivacy.hidesSponsoredContent")
        request = code.index("Api.functions.contacts.getSponsoredPeers")
        self.assertLess(guard, request)
        self.assertGreater(code.index("account.postbox.transaction"), request)

    def test_native_settings_binds_to_the_selected_context(self):
        code = UI.read_text()
        self.assertIn("jerkgramHideSponsoredContent(account: context.account)", code)
        self.assertIn("setJerkgramHideSponsoredContent(account: context.account", code)
        self.assertIn("entries.append(.hideSponsoredContent(", code)


if __name__ == "__main__":
    unittest.main()
