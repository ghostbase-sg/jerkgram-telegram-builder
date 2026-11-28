"""Exact JSONL transaction stage and real-store concurrent append fixture."""
from pathlib import Path
import sys
import tempfile
import shutil
import subprocess
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from check_storage_safety import native, stages


def gate(predecessor=ROOT / 'work/swiftgram-src'):
    stage = 'settings2-store-transaction'
    values = stages.manifest(stage)
    with tempfile.TemporaryDirectory(prefix='settings2-store-transaction-') as temporary:
        source = Path(temporary)
        for name in values['owners']:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(predecessor / name, target)
        stages.apply_stage(source, stage)
        stages.apply_stage(source, stage)
        store = (source / 'submodules/JerkgramCore/Sources/JerkgramStore.swift').read_text()
        transaction = (source / 'submodules/JerkgramCore/Sources/JerkgramArchiveTransaction.swift').read_text()
        assert 'private static let sharedLock = NSRecursiveLock()' in store
        assert 'public func withExclusiveAccess<T>(_ body: () throws -> T) rethrows -> T' in store
        assert 'try store.withExclusiveAccess(operation)' in transaction
        assert 'private static func applyUnlocked(' in transaction
        native(source, predecessor, fixture='StoreTransactionTests.swift')
        subprocess.run(['git', 'apply', '--reverse', str(ROOT / 'patches' / (stage + '.patch'))], cwd=source, check=True)
        for name, row in values['owners'].items():
            assert stages.digest((source / name).read_bytes()) == row['before_sha256']
        owner = next(iter(values['owners']))
        with (source / owner).open('ab') as stream:
            stream.write(b'\n// changed transaction parent\n')
        snapshot = {name: (source / name).read_bytes() for name in values['owners']}
        try:
            stages.apply_stage(source, stage)
        except RuntimeError:
            pass
        else:
            raise AssertionError('store stage accepted changed parent')
        assert snapshot == {name: (source / name).read_bytes() for name in values['owners']}
    print('PASS JSONL transaction stage apply/reapply/reverse/refusal; native execution separate')


if __name__ == '__main__':
    gate()
