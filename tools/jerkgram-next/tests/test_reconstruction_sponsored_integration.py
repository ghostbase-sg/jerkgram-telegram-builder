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

    def test_both_chat_projections_use_the_account_transaction(self):
        code = (CORE / "TelegramEngine/Messages/AdMessages.swift").read_text()
        self.assertEqual(code.count("JerkgramSponsoredContentSettings.read(transaction: transaction)"), 2)
        self.assertEqual(code.count("settings.includes(isSponsored: message.messageType == .sponsored)"), 2)
        self.assertIn("CachedState.setCached", code)

    def test_paid_search_can_avoid_the_request(self):
        code = (CORE / "TelegramEngine/Peers/AdPeers.swift").read_text()
        guard = code.index("guard !hideSponsored")
        self.assertLess(guard, code.index("Api.functions.contacts.getSponsoredPeers"))
        self.assertIn("JerkgramSponsoredContentSettings.read(transaction: transaction)", code)

    def test_native_settings_binds_to_the_selected_context(self):
        code = UI.read_text()
        self.assertIn("jerkgramHideSponsoredContent(account: context.account)", code)
        self.assertIn("setJerkgramHideSponsoredContent(account: context.account", code)
        self.assertIn("entries.append(.hideSponsoredContent(", code)


if __name__ == "__main__":
    unittest.main()
