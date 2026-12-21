"""Opt-in local probe. Requires a scratch filesystem with sparse-file support.
Run with TMPDIR on the archive volume. Never touches a live Bazel tree.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/jg-build'))
import winter_cache as cache


def main():
    policy = dict(source_run='1', source_attempt='1', source_sha='a'*40, checkout_sha='a'*40,
                  toolchain_namespace='settings2-public-release-v1-' + 'b'*64)
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        tree = base / 'snapshot'
        for kind in ('ac', 'cas'):
            (tree / kind).mkdir(parents=True)
        (tree / 'ac/key').write_bytes(b'ac-test')
        payload = tree / 'cas/large'
        with payload.open('xb') as f:
            f.truncate(1 << 20)
            if os.fstat(f.fileno()).st_blocks * 512 >= 1 << 20:
                raise RuntimeError('Sparse file support required')
            f.truncate((33 << 30) + (256 << 20))
        policy['index_sha256'] = cache.prepare(tree, policy)
        print('PASS actual large producer', round(time.monotonic()-start, 1), flush=True)
        output = base / 'fixture.zip'
        with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for path in (tree / 'ac/key', payload, tree / cache.INDEX):
                archive.write(path, path.relative_to(tree))
        print('PASS ZIP64 fixture', output.stat().st_size, round(time.monotonic()-start, 1), flush=True)
        with zipfile.ZipFile(output) as archive:
            records, total = cache.inspect(archive, policy)
            assert total == payload.stat().st_size + 7 and len(records) == 2
            for name, record in records.items():
                with archive.open(name) as f:
                    assert cache.transfer(f) == record[:3]
        print('PASS inspected and streamed all logical bytes', total, round(time.monotonic()-start, 1))


if __name__ == '__main__':
    main()
