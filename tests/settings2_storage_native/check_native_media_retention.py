"""Exact two-stage source preparation and real-core native media regressions."""
from pathlib import Path
import sys
import tempfile
import shutil
import subprocess
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from check_storage_safety import native, stages


def contract(source):
    core = (source / 'submodules/JerkgramCore/Sources/JerkgramRetention.swift').read_text()
    enqueue = (source / 'submodules/TelegramCore/Sources/PendingMessages/EnqueueMessage.swift').read_text()
    assert 'public enum JerkgramNativeMediaRetentionEngine' in core
    assert 'jerkgram.nativeMedia.compatibilityOwner' in core
    assert 'jerkgram.Settings.ActiveProjectionAccount.V176' in core
    assert 'public static func nativeMediaAccountPolicy(' in core
    assert 'lastCleanupTimestamp[accountPeerId]' in enqueue
    assert 'defaults.object(forKey: ghostBaseDeletedMedia' not in enqueue
    assert 'JerkgramNativeMediaRetentionEngine.cleanupPaths(' in enqueue
    assert 'self.queue.async { self.cleanupIfNeeded(accountPeerId: accountPeerId, mediaBox: mediaBox) }' in enqueue
    for name, count in [('State/Sync/StateReplay+Messages.swift', 2), ('TelegramEngine/Messages/DeleteMessagesInteractively.swift', 1)]:
        text = (source / 'submodules/TelegramCore/Sources' / name).read_text()
        import re
        assert len(re.findall(r'ghostBaseScheduleDeletedMediaPreservation\(\s+accountPeerId: accountPeerId.toInt64\(\),', text)) == count


def gate(predecessor=ROOT / 'work/swiftgram-src'):
    safety = stages.manifest('settings2-storage-safety')
    stage = 'settings2-native-media-retention'
    values = stages.manifest(stage)
    with tempfile.TemporaryDirectory(prefix='settings2-native-media-') as temporary:
        source = Path(temporary)
        for name in set(safety['owners']) | set(values['owners']):
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(predecessor / name, target)
        stages.apply_stage(source, 'settings2-storage-safety')
        stages.apply_stage(source, stage)
        contract(source)
        stages.apply_stage(source, stage)
        native(source, predecessor, fixture='NativeMediaRetentionTests.swift')
        subprocess.run(['git', 'apply', '--reverse', str(ROOT / 'patches' / (stage + '.patch'))], cwd=source, check=True)
        for name, row in values['owners'].items():
            assert stages.digest((source / name).read_bytes()) == row['before_sha256']
        owner = next(iter(values['owners']))
        with (source / owner).open('ab') as stream:
            stream.write(b'\n// changed native media parent\n')
        snapshot = {name: (source / name).read_bytes() for name in values['owners']}
        try:
            stages.apply_stage(source, stage)
        except RuntimeError:
            pass
        else:
            raise AssertionError('native media stage accepted changed parent')
        assert snapshot == {name: (source / name).read_bytes() for name in values['owners']}
    print('PASS native media exact stage apply/reapply/reverse/refusal; native execution separate')


if __name__ == '__main__':
    gate()
