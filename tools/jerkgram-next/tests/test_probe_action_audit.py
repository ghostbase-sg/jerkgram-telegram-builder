import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_probe_actions as audit


CA = ("external/rules_python++python+python_3_11_aarch64-apple-darwin/"
      "lib/python3.11/site-packages/pip/_vendor/certifi/cacert.pem")
WHEEL_CA = "external/rules_python++config+pypi__pip/pip/_vendor/certifi/cacert.pem"
FIXTURE = b"synthetic bytes standing in for the pinned CA bundle"


def graph(source, *, args=(), mnemonic="SwiftCompile", output="out/object.o", env=()):
    return {
        "pathFragments": [{"id": 1, "label": source}, {"id": 2, "label": output}],
        "artifacts": [{"id": 1, "pathFragmentId": 1}, {"id": 2, "pathFragmentId": 2}],
        "actions": [{"mnemonic": mnemonic, "actionKey": "test-key", "primaryOutputId": 2,
                     "outputIds": [2], "arguments": args, "environmentVariables": env}],
    }


class ProbeActionAuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.external = Path(temp.name)
        pins = {path: hashlib.sha256(FIXTURE).hexdigest() for path in (CA, WHEEL_CA)}
        pin_patch = patch.dict(audit.__dict__, {"PUBLIC_CA_PINS": pins})
        pin_patch.start()
        self.addCleanup(pin_patch.stop)
        for path in pins:
            candidate = self.external / path.removeprefix("external/")
            candidate.parent.mkdir(parents=True, exist_ok=True)
            candidate.write_bytes(FIXTURE)

    def test_only_pinned_ca_input_and_its_exact_argument_are_allowed(self):
        for path in (CA, WHEEL_CA):
            with self.subTest(path=path):
                self.assertEqual(
                    audit.snapshot(graph(path, args=[path, "--ca=" + path]), external_root=self.external),
                    {"SwiftCompile:out/object.o": "test-key"},
                )

    def test_ca_pin_mismatch_and_missing_file_fail_closed(self):
        candidate = self.external / CA.removeprefix("external/")
        for value in (b"-----BEGIN PRIVATE KEY-----", None):
            with self.subTest(value=value):
                if value is None:
                    candidate.unlink()
                else:
                    candidate.write_bytes(value)
                with self.assertRaises(SystemExit):
                    audit.snapshot(graph(CA), external_root=self.external)

    def test_untrusted_paths_and_signing_remain_blocked(self):
        for source in ("custom/pip/_vendor/certifi/cacert.pem", "external/fake/" + CA,
                       "external/fake/private.key", "build-system/fake-codesigning/certs/Public.cer",
                       "build-system/fake-codesigning/certs/SelfSigned.p12",
                       "build-system/fake-codesigning/profiles/Telegram.mobileprovision"):
            with self.subTest(source=source), self.assertRaises(SystemExit):
                audit.snapshot(graph(source), external_root=self.external)

    def test_trusted_ca_cannot_be_a_generated_output_or_hide_another_input(self):
        probes = [graph("source.swift", output=CA),
                  graph(CA, args=["--ca=" + CA + ",private.key"]),
                  graph(CA, args=["--ca=" + CA + ".bak"]),
                  graph(CA, args=["--ca=" + CA, "--identity=build/signing.p12"]),
                  graph(CA, mnemonic="CodeSign"),
                  graph(CA, env=[{"key": "SIGNING_TOKEN"}])]
        for candidate in probes:
            with self.subTest(candidate=candidate), self.assertRaises(SystemExit):
                audit.snapshot(candidate, external_root=self.external)
