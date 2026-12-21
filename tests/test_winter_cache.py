"""Offline v2 publication and consumer invariants. No Bazel or GitHub needed."""
from pathlib import Path
import tempfile
import os
import subprocess
import unittest
import sys
import zipfile
import json
import warnings
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/jg-build'))
import winter_cache as cache


class Cache(unittest.TestCase):
    def setUp(self):
        session = tempfile.TemporaryDirectory()
        self.addCleanup(session.cleanup)
        self.root = Path(session.name)
        self.source = self.root / 'source'
        self.dest = self.root / 'restored'
        self.archive = self.root / 'seed.zip'
        self.policy = dict(source_run='1', source_attempt='1', source_sha='a'*40, checkout_sha='a'*40,
                           toolchain_namespace='settings2-public-release-v1-' + 'b'*64)
        self.files = {'ac/aa/key': b'record', 'cas/ab/.blob': b'content', 'cas/zero': b''}
        for name, data in self.files.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def prepare(self):
        self.policy['index_sha256'] = cache.prepare(self.source, self.policy)
        self.files[cache.INDEX] = (self.source / cache.INDEX).read_bytes()

    def pack(self, extra=None):
        with zipfile.ZipFile(self.archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            for name, data in self.files.items():
                z.writestr(name, data)
            if extra:
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore', UserWarning)
                    z.writestr(extra, b'')
        self.policy['artifact_zip_sha256'] = cache.sha256(self.archive)

    def rejected(self):
        with self.assertRaises(ValueError):
            cache.restore(self.archive, self.dest, self.policy)
        self.assertFalse(self.dest.exists())

    def test_v2_budget_and_exact_boundary(self):
        self.assertEqual(cache.MAX_BYTES, 40 << 30)
        self.assertEqual((cache.MAX_ZIP, cache.MAX_INDEX, cache.MAX_FILES, cache.RESERVE),
                         (20 << 30, 64 << 20, 250000, 2 << 30))
        with patch.object(cache, 'MAX_BYTES', 12), self.assertRaisesRegex(ValueError, 'bytes 13 > 12'):
            self.prepare()
        with patch.object(cache, 'MAX_FILES', 2), self.assertRaisesRegex(ValueError, 'files 3 > 2'):
            self.prepare()
        self.assertFalse((self.source / cache.INDEX).exists())
        with patch.object(cache, 'MAX_BYTES', 13), patch.object(cache, 'MAX_FILES', 3):
            self.prepare()
            self.pack()
            cache.restore(self.archive, self.dest, self.policy)

    def test_receipt_cli_and_next_reader(self):
        self.prepare()
        self.pack()
        metadata = self.root / 'artifact.json'
        receipt = self.root / 'receipt.json'
        meta = dict(id=19, name='test-baseline', size_in_bytes=self.archive.stat().st_size,
                    digest='sha256:' + self.policy['artifact_zip_sha256'])
        metadata.write_text(json.dumps(meta))
        # Local Range responder only. Exercise the real CLI and range reader.
        gh = self.root / 'gh'
        gh.write_text("""#!/usr/bin/env python3
import os, sys
assert sys.argv[1:4] == ['api', 'repos/ghostbase-sg/jerkgram-telegram-builder/actions/artifacts/19/zip', '-H']
start, end = map(int, sys.argv[4].split('=')[1].split('-'))
with open(os.environ['FIXTURE'], 'rb') as f:
    f.seek(start)
    sys.stdout.buffer.write(f.read(end - start + 1))
""")
        gh.chmod(0o700)
        env = dict(os.environ, GITHUB_RUN_ID='1', GITHUB_RUN_ATTEMPT='1',
                   GITHUB_SHA=self.policy['source_sha'], GITHUB_REF_NAME='codex/winter-next',
                   NAMESPACE=self.policy['toolchain_namespace'], INDEX=self.policy['index_sha256'],
                   PATH=str(self.root) + os.pathsep + os.environ['PATH'], FIXTURE=str(self.archive))
        cmd = [sys.executable, '-B', cache.__file__, 'receipt', metadata, receipt]
        subprocess.run(cmd, check=True, env=env)
        seed = json.loads(receipt.read_text())
        self.assertEqual(seed['installer_sha256'], cache.sha256(Path(cache.__file__)))
        self.assertEqual(seed['artifact_zip_sha256'], self.policy['artifact_zip_sha256'])
        cache.restore(self.archive, self.dest, seed)
        receipt.unlink()
        for bad in (dict(INDEX='0'*64), dict(GITHUB_RUN_ID='2')):
            result = subprocess.run(cmd, env=dict(env, **bad), capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(receipt.exists())

    def test_roundtrip(self):
        self.prepare()
        self.pack()
        cache.restore(self.archive, self.dest, self.policy)
        self.assertFalse((self.dest / cache.INDEX).exists())
        for name, value in self.files.items():
            if name != cache.INDEX:
                self.assertEqual(value, (self.dest / name).read_bytes())
                self.assertEqual((self.source / name).stat().st_mtime_ns, (self.dest / name).stat().st_mtime_ns)
        with self.assertRaises(ValueError):
            cache.restore(self.archive, self.dest, self.policy)

    def test_no_truncation(self):
        for limit in ('MAX_BYTES', 'MAX_FILES', 'MAX_INDEX'):
            with patch.object(cache, limit, 1), self.assertRaises(ValueError):
                self.prepare()
        self.assertFalse((self.source / cache.INDEX).exists())
        self.prepare()
        self.pack()
        for limit in ('MAX_BYTES', 'MAX_FILES', 'MAX_INDEX', 'MAX_ZIP'):
            with patch.object(cache, limit, 1):
                self.rejected()

    def test_wrong_identity(self):
        self.prepare()
        self.pack()
        for k in self.policy:
            with patch.dict(self.policy, {k: '9'*len(self.policy[k])}):
                self.rejected()

    def test_exact_membership(self):
        self.prepare()
        for name in ['ac/aa/key', '../escape', '/absolute', 'other/foo', 'cas/foo']:
            self.pack(name)
            self.rejected()
        self.files.pop('cas/zero')
        self.pack()
        self.rejected()

    def test_corrupt_content(self):
        self.prepare()
        self.files['ac/aa/key'] = b'change'
        self.pack()
        self.rejected()

    def test_inner_digest_atomic_failure(self):
        self.prepare()
        doc = json.loads(self.files[cache.INDEX])
        doc['files']['cas/zero'][2] = 'f'*64
        self.files[cache.INDEX] = json.dumps(doc).encode()
        self.policy['index_sha256'] = cache.hashlib.sha256(self.files[cache.INDEX]).hexdigest()
        self.pack()
        self.rejected()
        self.assertEqual(set(self.root.iterdir()), {self.source, self.archive})

    def test_low_disk(self):
        with patch.object(cache, 'RESERVE', 1 << 60), self.assertRaises(ValueError):
            self.prepare()
        self.prepare()
        self.pack()
        with patch.object(cache, 'RESERVE', 1 << 60):
            self.rejected()

    def test_links_and_collisions(self):
        link = self.source / 'ac/link'
        link.symlink_to(self.source / 'cas')
        with self.assertRaises(ValueError):
            self.prepare()
        link.unlink()
        (self.source / 'ac/aa/KEY').write_bytes(b'different')
        if (self.source / 'ac/aa/key').read_bytes() == b'record':
            with self.assertRaises(ValueError):
                self.prepare()

    def test_invalid_filenames(self):
        for name in ['ac/../x','ac//x','cas/.','/cas/key','ac/abc\\x','ac/./f','outside/key']:
            with self.assertRaises(ValueError):
                cache.valid_name(name)

    def test_pinned_successor(self):
        self.prepare()
        self.pack()
        policy = dict(self.policy, repository=cache.REPO, producer_job='compile',
                      source_branch='codex/winter-next', source_workflow=cache.WORKFLOW,
                      installer_sha256=cache.sha256(Path(cache.__file__)), artifact_id=42,
                      artifact_name='winter')
        artifact = dict(id=42, name='winter', expired=False, size_in_bytes=self.archive.stat().st_size,
                        digest='sha256:' + policy['artifact_zip_sha256'],
                        workflow_run=dict(id=1, head_sha=policy['source_sha']))
        repo = dict(full_name=cache.REPO)
        run = dict(id=1, run_attempt=1, head_sha=policy['source_sha'], repository=repo,
                   head_repository=repo, head_branch=policy['source_branch'], path=cache.WORKFLOW,
                   conclusion='success', event='workflow_dispatch')
        steps = [dict(name=name, conclusion='success') for name in (
            'Run native preflight before restoring AC/CAS',
            'Verify native coverage and compile the app once',
            'Audit actual iOS15 widget class layout before packaging',
            'Upload baseline independently of GitHub Cache')]
        jobs = dict(jobs=[dict(name='compile', conclusion='success', steps=steps),
                          dict(name='baseline-receipt', conclusion='success')])

        def download(args, stdout, check):
            self.assertEqual(args, ['gh', 'api', 'repos/' + cache.REPO + '/actions/artifacts/42/zip'])
            stdout.write(self.archive.read_bytes())

        for obj, change in [(artifact, dict(expired=True)), (run, dict(head_sha='f'*40)),
                            (jobs['jobs'][1], dict(conclusion='failure')),
                            (steps[0], dict(conclusion='skipped')),
                            (policy, dict(installer_sha256='0'*64))]:
            with patch.dict(obj, change), patch.object(cache, 'gh_json', side_effect=[artifact, run, jobs]), \
                    patch.object(cache.subprocess, 'run') as download_cmd, self.assertRaises(ValueError):
                cache.fetch(policy, self.dest)
            download_cmd.assert_not_called()
        with patch.object(cache, 'gh_json', side_effect=[artifact, run, jobs]), \
                patch.object(cache.subprocess, 'run', side_effect=download):
            cache.fetch(policy, self.dest)
        self.assertEqual((self.dest/'cas/ab/.blob').read_bytes(), b'content')

    def test_consume_scratch_only(self):
        self.prepare()
        self.pack()
        original = self.archive.read_bytes()
        scratch = self.root / 'download.zip'
        scratch.write_bytes(original)
        with patch.object(cache, 'RECLAIM', 1):
            cache.restore(scratch, self.dest, self.policy, consume_download=True)
        self.assertEqual(self.archive.read_bytes(), original)
        self.assertLess(scratch.stat().st_size, len(original))
        for name, value in self.files.items():
            if name != cache.INDEX:
                self.assertEqual((self.dest/name).read_bytes(), value)
                self.assertEqual((self.dest/name).stat().st_mtime_ns, (self.source/name).stat().st_mtime_ns)

    def test_partial_reclaim_failure_is_atomic(self):
        self.prepare()
        doc = json.loads(self.files[cache.INDEX])
        doc['files']['ac/aa/key'][2] = 'f'*64
        self.files[cache.INDEX] = json.dumps(doc).encode()
        self.policy['index_sha256'] = cache.hashlib.sha256(self.files[cache.INDEX]).hexdigest()
        self.pack()
        with patch.object(cache, 'RECLAIM', 1), self.assertRaisesRegex(ValueError, 'Incorrect cache payload'):
            cache.restore(self.archive, self.dest, self.policy, consume_download=True)
        self.assertEqual(set(self.root.iterdir()), {self.source, self.archive})

    def test_receipt_ranges(self):
        self.prepare()
        self.pack()
        reader = cache.RemoteZip('unused', self.archive.stat().st_size)
        reader.start, reader.data = 0, self.archive.read_bytes()
        with zipfile.ZipFile(reader) as z:
            rows, size = cache.inspect(z, self.policy)
        self.assertEqual(len(rows), 3)
        self.assertEqual(size, 13)


if __name__ == '__main__':
    unittest.main()
