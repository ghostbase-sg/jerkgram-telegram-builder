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
        self.assertEqual(len(data['owners']), 679)
        self.assertIn('//submodules/TelegramUI:TelegramUIResources', resource_targets(data['owners']))
        self.assertEqual(len(EXCLUSIVE_FILES), 44)
        self.assertEqual(EXCLUSIVE_FILES, {key for key in data['owners'] if '/JGEx1-' in key})
        self.assertEqual(len(TRIO_FILES), 33)
        self.assertEqual(TRIO_FILES, {key for key in data['owners'] if '/JGTrio1-' in key})
        self.assertIn('tests/winter/check-trio-bundle.py', WORKFLOW)
        seed = (base / 'winter-seed.json').read_bytes()
        self.assertEqual(json.loads(seed)['artifact_id'], 17434456448)
        self.assertEqual(json.loads(seed)['source_sha'], '9f1ccec4ad5f1c63a8911633a1aff627401e8987')
        self.assertEqual(json.loads(seed)['artifact_zip_sha256'], '527fae4907474c3cea84be083ead13d23a8a51c0fb5fd829f8146a5d0d6896d9')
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
        self.assertIn("github.ref == 'refs/heads/codex/winter-217'", WORKFLOW)
        self.assertIn('default: stop', WORKFLOW)
        package = WORKFLOW.split('\n  device-package:\n', 1)[1].split('\n  package-sealed-', 1)[0]
        self.assertIn('    needs: compile\n', package)
        self.assertNotIn('baseline-receipt', package)
        self.assertIn("needs.compile.result == 'success'", package)
        self.assertIn("needs.compile.outputs.raw-id != ''", package)
        self.assertIn('needs.compile.outputs.attempt == github.run_attempt', package)
        self.assertIn('    uses: ./.github/workflows/settings2-phase1-package.yml', package)
        self.assertIn('      device-test-only: true', package)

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
