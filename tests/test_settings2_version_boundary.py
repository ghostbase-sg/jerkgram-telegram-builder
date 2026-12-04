from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from settings2_version_boundary import runtime_identity


class VersionBoundaryTests(unittest.TestCase):
    def test_only_numeric_build_literal_is_replaced(self):
        source = 'public static let displayVersion = "1.3.0 beta 1"\n    public static let build = "193"\n'
        self.assertEqual(runtime_identity(source),
                         'public static let displayVersion = "1.3.0 beta 1"\n'
                         '    public static let build = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "unknown"\n')

    def test_noncanonical_inputs_fail_closed(self):
        line = '    public static let build = "193"\n'
        for text in ('', line * 2, line.replace('193', 'other')):
            with self.subTest(text=text), self.assertRaises(ValueError):
                runtime_identity(text)
