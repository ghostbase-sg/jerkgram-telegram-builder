"""Offline checks for the isolated Winter candidate."""
import hashlib
import io
import json
from pathlib import Path
from unittest.mock import patch
import sys
import unittest
import zipfile

from check_bundle import check_bundle

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from compile_settings2_135_modules import TRIO_FILES, EXCLUSIVE_FILES, resource_targets
from package_jg13 import native_files_candidate
from settings2_release import configuration

WORKFLOW = (ROOT / '.github/workflows/build-official.yml').read_text()
CATALOG = 'Payload/Telegram.app/Assets.car'
ENTRY = dict(Name='SGSnowflake', Scale=3, PixelWidth=128, PixelHeight=128)


def archive(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as output:
        output.writestr('Payload/Telegram.app/Info.plist', b'')
        for path, content in files:
            output.writestr(path, content)
    return data


class Candidate(unittest.TestCase):
    def test_projection(self):
        base = ROOT / 'patches/settings2-13.5'
        manifest = (base / 'manifest.json').read_bytes()
        self.assertIn(hashlib.sha256(manifest).hexdigest(), WORKFLOW)
        data = json.loads(manifest)
        self.assertEqual(len(data['owners']), 958)
        self.assertIn('//submodules/TelegramUI:TelegramUIResources', resource_targets(data['owners']))
        self.assertEqual(len(EXCLUSIVE_FILES), 44)
        self.assertEqual(EXCLUSIVE_FILES, {key for key in data['owners'] if '/JGEx1-' in key})
        self.assertEqual(len(TRIO_FILES), 33)
        self.assertEqual(TRIO_FILES, {key for key in data['owners'] if '/JGTrio1-' in key})
        self.assertIn('tests/winter/check-trio-bundle.py', WORKFLOW)
        seed = (base / 'winter-seed.json').read_bytes()
        self.assertEqual(json.loads(seed)['artifact_id'], 17892742501)
        self.assertEqual(json.loads(seed)['source_sha'], '88fb1857085a4f181c5d5c575aab76da8b44f16f')
        self.assertEqual(json.loads(seed)['artifact_zip_sha256'], 'ea05885a65025094fd5763a82701cf51678e96eeefa83c442570056e8456de06')
        self.assertIn(hashlib.sha256(seed).hexdigest(), WORKFLOW)
        self.assertIn('tests/winter/check_personalization.py', WORKFLOW)
        patch = (base / 'candidate.patch').read_bytes()
        self.assertEqual(hashlib.sha256(patch).hexdigest(), data['patch_sha256'])
        self.assertIn(b'GIT binary patch', patch)
        self.assertEqual(data['owners']['submodules/TelegramUI/Resources/SGNY.xcassets/SGSnowflake.imageset/SGSnowflake.png']['after_sha256'],
                         '60ac39b2635407207d8f5f39e5c6e20139d2854e50af2afba4392ecec7f645a1')

    def test_manual(self):
        self.assertIn("\non:\n  workflow_dispatch:", WORKFLOW)
        self.assertNotIn('\n  push:', WORKFLOW)
        self.assertIn("github.ref == 'refs/heads/codex/winter-220'", WORKFLOW)
        self.assertIn('default: stop', WORKFLOW)
        package = WORKFLOW.split('\n  device-package:\n', 1)[1].split('\n  package-sealed-', 1)[0]
        self.assertIn('    needs: compile\n', package)
        self.assertNotIn('baseline-receipt', package)
        self.assertIn("needs.compile.result == 'success'", package)
        self.assertIn("needs.compile.outputs.raw-id != ''", package)
        self.assertIn('needs.compile.outputs.attempt == github.run_attempt', package)
        self.assertIn('    uses: ./.github/workflows/settings2-phase1-package.yml', package)
        self.assertIn('      device-test-only: true', package)

    def test_preserve_accepted_picker_in_next_candidate(self):
        for value in (None, True, 218.0, [], "0218", "+218", "2_18", "218.0", "218"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                native_files_candidate(dict(build_number=value, release_type="Candidate", native_files_candidate=False))
        for number in (217, 218, 219, 220):
            enabled = dict(build_number=number, release_type="Candidate", native_files_candidate=True)
            self.assertTrue(native_files_candidate(enabled))
            for invalid in (
                dict(build_number=number, release_type="Candidate"),
                dict(enabled, native_files_candidate=False),
                dict(enabled, native_files_candidate=1),
                dict(enabled, release_type="Stable"),
                dict(enabled, build_number=str(number), native_files_candidate=False),
                dict(enabled, build_number=float(number)),
                dict(enabled, build_number=221),
            ):
                with self.subTest(config=invalid), self.assertRaises(RuntimeError):
                    native_files_candidate(invalid)

    def test_files(self):
        config = configuration()
        self.assertTrue(native_files_candidate(config))
        for changes in ([dict(build_number=n) for n in range(205, 217)] +
                        [dict(release_type='Stable'), dict(native_files_candidate=1), dict(native_files_candidate=False)]):
            with self.assertRaises(RuntimeError):
                native_files_candidate({**config, **changes})

    @patch('check_bundle.catalog_info', return_value=[ENTRY])
    def test_catalog(self, info):
        check_bundle(archive([(CATALOG, b'catalog')]))
        info.assert_called_once_with(b'catalog')

    @patch('check_bundle.catalog_info')
    def test_reject_invalid_resource(self, info):
        for entries in [[], [dict(ENTRY, Scale=1)], [dict(ENTRY, Name='other')], [dict(ENTRY, PixelWidth=64)]]:
            info.return_value = entries
            with self.assertRaises(ValueError):
                check_bundle(archive([(CATALOG, b'bad')]))
        info.return_value = [ENTRY]
        for files in [[], [(CATALOG, b'ok'), ('Payload/Telegram.app/SGSnowflake.png', b'old')]]:
            with self.assertRaises(ValueError):
                check_bundle(archive(files))


if __name__ == '__main__':
    unittest.main()
