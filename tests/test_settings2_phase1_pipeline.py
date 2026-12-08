import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tools/jg-build")]
import settings2_phase1 as phase1
from package_jg13 import release_metadata
from profile_report import summarize
from check_version import check
import json


class Settings2PipelineTests(unittest.TestCase):
    def test_api_overlay_normalizes_to_exact_previous_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            owner = source / phase1.CONFIG_OWNER
            owner.parent.mkdir(parents=True)
            original = "init {\n        " + phase1.API_ANCHOR + "\n}\n"
            owner.write_text(original)
            with patch.dict(os.environ, {}, clear=True), patch.object(phase1, "configure_build_inputs") as prepare:
                phase1.public_inputs(source)
            self.assertEqual(phase1.verify_overlay(owner), original.encode())
            self.assertEqual(prepare.call_args.kwargs["api"][1], "0" * 32)
            with patch.dict(os.environ, {"JERKGRAM_TELEGRAM_API_HASH": "sensitive"}):
                with self.assertRaises(RuntimeError):
                    phase1.public_inputs(source)

    def test_full_release_keeps_optimization_extensions_and_no_watch(self):
        flags = phase1.release_flags()
        self.assertIn("opt", flags)
        self.assertIn("--//Telegram:disableExtensions=false", flags)
        self.assertIn("--//Telegram:embedWatchApp=false", flags)
        self.assertIn("--features=disable_legacy_signing", flags)

    def test_stable_build_201_identity_is_packaging_metadata(self):
        config = phase1.configuration()
        self.assertEqual(config["build_number"], 201)
        self.assertEqual(config["release_type"], "Stable")
        self.assertEqual(config["product_version"], "1.3.0")
        self.assertEqual(config["bundle_short_version"], "13.5")
        self.assertEqual(config["artifact_suffix"], "")
        self.assertEqual(release_metadata(config), {
            "JerkgramProductDisplayVersion": "1.3.0", "JerkgramProductTechnicalVersion": "1.3.0"})
        self.assertIn("--define=buildNumber=201", phase1.release_flags())
        self.assertFalse(any("1.3.0" in flag for flag in phase1.release_flags()))

    def test_native_preflight_precedes_cache_and_requires_exact_receipt(self):
        workflow = (ROOT / ".github/workflows/settings2-phase1.yml").read_text()
        self.assertLess(workflow.index("--preflight-only"), workflow.index("Restore and verify the full AC/CAS from Build 200"))
        self.assertLess(workflow.index("Restore and verify the full AC/CAS from Build 200"), workflow.index("--compile-prepared"))
        runner = (ROOT / "scripts/build_jerkgram_settings2.sh").read_text()
        self.assertIn('test "$(cat "$receipt")" = "$(receipt_identity)"', runner)
        self.assertIn("--verify-public", runner)
        self.assertLess(runner.index("check_profile_archive.py"), runner.index('receipt_identity > "$receipt"'))

    def test_cquery_preserves_swift_source_path_spaces(self):
        path = "//submodules/SettingsUI:Sources/Privacy and Security/PrivacyIntroController.swift"
        self.assertEqual(phase1.configured_labels(path + " (null)\n@@//Telegram:Telegram (6f11bcd)\n"),
                         {path, "//Telegram:Telegram"})

    def test_profile_counts_critical_action_and_worker_span(self):
        result = summarize([
            {"ph": "M", "name": "thread_name", "pid": 1, "tid": 2, "args": {"name": "Critical Path"}},
            {"ph": "X", "name": "Swift compile", "pid": 1, "tid": 2, "cat": "critical path component", "dur": 4000000},
            {"ph": "X", "name": "work", "pid": 1, "tid": 3, "cat": "worker working", "dur": 2000000},
        ])
        self.assertEqual(result["critical_actions_seconds"], 4)
        self.assertEqual(result["worker_span_seconds"]["worker working"], 2)

    def test_lock_rejects_modified_runner(self):
        tools = ROOT / "tools/jg-build"
        lock = json.loads((tools / "release-lock.json").read_text())
        self.assertEqual(check(tools, lock), "1.0.0-pilot")
        lock["sha256"]["build.py"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "build.py"):
            check(tools, lock)


if __name__ == "__main__":
    unittest.main()
