import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tools/jg-build")]
import settings2_phase1 as phase1
import baseline
import cache_snapshot
import hashlib
from package_jg13 import release_metadata, native_files_candidate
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

    def test_candidate_build_213_identity_is_packaging_metadata(self):
        config = phase1.configuration()
        self.assertEqual(config["build_number"], 213)
        self.assertEqual(config["release_type"], "Candidate")
        self.assertTrue(native_files_candidate(config))
        self.assertFalse(native_files_candidate({"release_type": "Stable", "build_number": 203}))
        with self.assertRaises(RuntimeError):
            native_files_candidate({"native_files_candidate": True, "release_type": "Stable", "build_number": 213})
        with self.assertRaises(RuntimeError):
            native_files_candidate({"native_files_candidate": True, "release_type": "Candidate", "build_number": 204})
        self.assertEqual(config["product_version"], "1.3.1")
        self.assertEqual(config["bundle_short_version"], "13.5")
        self.assertEqual(config["artifact_suffix"], "")
        self.assertEqual(release_metadata(config), {
            "JerkgramProductDisplayVersion": "1.3.1", "JerkgramProductTechnicalVersion": "1.3.1"})
        self.assertIn("--define=buildNumber=213", phase1.release_flags())
        self.assertFalse(any("1.3.1" in flag for flag in phase1.release_flags()))

    def test_device_test_only_workflow_does_not_publish_release(self):
        workflow = (ROOT / ".github/workflows/build-official.yml").read_text()
        self.assertIn("inputs.candidate == 'winter-213'", workflow)
        self.assertIn("device-test-only: true", workflow)
        self.assertNotIn("\n  package:\n", workflow)
        self.assertNotIn("\n  version-package:\n", workflow)
        self.assertIn("Audit actual iOS15 widget class layout before packaging", workflow)
        self.assertIn("steps.widget_layout.outcome == 'success'", workflow)
        self.assertIn("Restore and verify the full AC/CAS from Build 212 or an explicit fallback", workflow)
        package = (ROOT / ".github/workflows/settings2-phase1-package.yml").read_text()
        self.assertIn("Jerkgram-1.3.1-Build213.ipa", package)
        self.assertIn("DEVICE_TEST_ONLY", package)
        self.assertIn("check_native_files_candidate.py", package)
        self.assertIn("Audit actual iOS15 widget class layout before packaging", package)

    def test_native_preflight_precedes_cache_and_requires_exact_receipt(self):
        workflow = (ROOT / ".github/workflows/build-official.yml").read_text()
        self.assertLess(workflow.index("--preflight-only"), workflow.index("Restore and verify the full AC/CAS"))
        self.assertLess(workflow.index("Restore and verify the full AC/CAS"), workflow.index("--compile-prepared"))
        runner = (ROOT / "scripts/build_jerkgram_settings2.sh").read_text()
        self.assertIn('test "$(cat "$receipt")" = "$(receipt_identity)"', runner)
        self.assertIn("--verify-public", runner)
        self.assertLess(runner.index("check_profile_archive.py"), runner.index('receipt_identity > "$receipt"'))

    def test_cache_budget_and_display_timeout_have_headroom(self):
        self.assertEqual(cache_snapshot.MAX_UNPACKED_BYTES, 24 << 30)
        self.assertEqual(baseline.MAX_UNPACKED_BYTES, cache_snapshot.MAX_UNPACKED_BYTES)
        self.assertGreater(cache_snapshot.MAX_UNPACKED_BYTES, 21_455_940 * 1024)
        self.assertEqual(baseline.MAX_ARCHIVE_BYTES, 12 << 30)
        installer = ROOT / "tools/jg-build/cache_snapshot.py"
        workflow = (ROOT / ".github/workflows/build-official.yml").read_text()
        self.assertIn(hashlib.sha256(installer.read_bytes()).hexdigest(), workflow)
        display = workflow.split("  display-tests:\n", 1)[1].split("  device-package:\n", 1)[0]
        self.assertIn("--test_timeout=1800", display)
        self.assertIn("timeout-minutes: 75", display)
        self.assertIn("--nocache_test_results", display)
        self.assertIn("//submodules/Display:DisplayTests", display)
        self.assertIn("//submodules/LegacyMediaPickerUI:LegacyMediaPickerUITests", display)
        self.assertIn("testDisappearanceDoesNotReleaseSourceBeforeLateResult", display)
        self.assertLess((ROOT / "scripts/build_jerkgram_settings2.sh").read_text().index("native_key_regression.py"),
                        (ROOT / "scripts/build_jerkgram_settings2.sh").read_text().index('receipt_identity > "$receipt"'))

    def test_cache_roundtrip_and_rejects_over_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            (source / "ac").mkdir(parents=True)
            (source / "cas").mkdir()
            (source / "ac/key").write_bytes(b"ac record")
            (source / "cas/content").write_bytes(b"blob")
            producer = dict(source_run="1", source_attempt="1", source_sha="a" * 40,
                            checkout_sha="a" * 40, toolchain_namespace="settings2-public-release-v1-" + "b" * 64)
            producer_path = root / "producer.json"
            producer_path.write_text(json.dumps(producer))
            with patch.object(baseline, "MAX_UNPACKED_BYTES", 4):
                with self.assertRaisesRegex(ValueError, "uncompressed size budget"):
                    baseline.seal(source, root / "too-large", producer_path)
            snapshot = root / "snapshot"
            baseline.seal(source, snapshot, producer_path)
            manifest = json.loads((snapshot / "cache.json").read_text())
            expected = {key: manifest[key] for key in ("source_sha", "toolchain_namespace", "type")}
            with self.assertRaisesRegex(ValueError, "uncompressed size budget"):
                cache_snapshot.install(snapshot / "cache.tar.zst", root / "rejected", manifest, expected, limit=4)
            self.assertFalse((root / "rejected").exists())
            installer = ROOT / "tools/jg-build/cache_snapshot.py"
            policy = {**producer, "installer_sha256": hashlib.sha256(installer.read_bytes()).hexdigest()}
            baseline.restore(snapshot, root / "restored", policy, installer)
            self.assertEqual((root / "restored/ac/key").read_bytes(), b"ac record")
            self.assertEqual((root / "restored/cas/content").read_bytes(), b"blob")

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
