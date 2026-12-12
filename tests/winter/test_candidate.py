"""Offline checks for the isolated Winter candidate."""
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import unittest
import zipfile

from check_bundle import check_bundle

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from compile_settings2_135_modules import resource_targets
from package_jg13 import native_files_candidate
from settings2_release import configuration

WORKFLOW = (ROOT / '.github/workflows/build-official.yml').read_text()
IMAGE = 'Payload/Telegram.app/SGSnowflake.png'
HEADER = b'\x89PNG\r\n\x1a\n'
SIZE = struct.pack('>I4sII', 13, b'IHDR', 128, 128)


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
        self.assertEqual(len(data['owners']), 511)
        self.assertIn('//submodules/TelegramUI:TelegramUIResources', resource_targets(data['owners']))
        patch = (base / 'candidate.patch').read_bytes()
        self.assertEqual(hashlib.sha256(patch).hexdigest(), data['patch_sha256'])
        self.assertIn(b'GIT binary patch', patch)
        self.assertEqual(data['owners']['submodules/TelegramUI/Resources/SGSnowflake.png']['after_sha256'],
                         '60ac39b2635407207d8f5f39e5c6e20139d2854e50af2afba4392ecec7f645a1')

    def test_manual(self):
        self.assertIn("\non:\n  workflow_dispatch:", WORKFLOW)
        self.assertNotIn('\n  push:', WORKFLOW)
        self.assertIn("github.ref == 'refs/heads/codex/winter-206'", WORKFLOW)
        self.assertIn('default: stop', WORKFLOW)
        self.assertIn("needs.baseline-receipt.result == 'success'", WORKFLOW)

    def test_files(self):
        config = configuration()
        self.assertTrue(native_files_candidate(config))
        for changes in [dict(build_number=205), dict(build_number=207),
                        dict(release_type='Stable'), dict(native_files_candidate=1)]:
            with self.assertRaises(RuntimeError):
                native_files_candidate({**config, **changes})

    def test_headers(self):
        for prefix in [b'', struct.pack('>I4sII', 4, b'CgBI', 0, 0)]:
            check_bundle(archive([(IMAGE, HEADER + prefix + SIZE)]))

    def test_reject_invalid_resource(self):
        valid = (IMAGE, HEADER + SIZE)
        nested = (IMAGE.replace('.app/', '.app/Resources/'), HEADER + SIZE)
        for files in [[], [nested], [valid, nested], [(IMAGE, b'bad')],
                      [(IMAGE, HEADER + SIZE[:-1] + b'X')]]:
            with self.assertRaises(ValueError):
                check_bundle(archive(files))


if __name__ == '__main__':
    unittest.main()
