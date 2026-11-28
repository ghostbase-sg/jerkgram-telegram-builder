"""Compile the shipping Foundation policy; missing Apple tools is an explicit skip."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Settings2GhostNativeTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("xcrun"), "SKIP: xcrun unavailable; native Swift policy NOT executed")
    def test_production_policy(self):
        with tempfile.TemporaryDirectory(prefix="settings2-ghost-") as directory:
            binary = Path(directory) / "ghost-policy-tests"
            subprocess.run([
                "xcrun", "swiftc", "-warnings-as-errors",
                str(ROOT / "scripts/settings2_payload/JerkgramGhostModePolicy.swift"),
                str(ROOT / "tests/settings2_ghost_native/main.swift"),
                "-o", str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
