"""Focused native fixture runner and exact source patch integration checks."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import jg132_beta3_stages as stages


def native(source, predecessor, fixture="StorageSafetyTests.swift"):
    compiler = shutil.which('swiftc')
    if not compiler:
        print('SKIP native Swift regressions: swiftc unavailable; source patch prepared, not runtime verified')
        return
    with tempfile.TemporaryDirectory(prefix='settings2-storage-native-') as temporary:
        directory = Path(temporary)
        core = predecessor / 'submodules/JerkgramCore/Sources'
        for path in core.glob('*.swift'):
            overlay = source / 'submodules/JerkgramCore/Sources' / path.name
            shutil.copyfile(overlay if overlay.exists() else path, directory / path.name)
        shutil.copyfile(HERE / fixture, directory / 'StorageSafetyTests.swift')
        executable = directory / 'storage-safety'
        subprocess.run([compiler, '-o', str(executable), *map(str, directory.glob('*.swift'))], check=True)
        subprocess.run([str(executable)], check=True)


def source_contract(source):
    archive = (source / 'submodules/JerkgramCore/Sources/JerkgramArchiveV2.swift').read_text()
    flow = (source / 'submodules/SettingsUI/Sources/Jerkgram/JerkgramArchiveFlowController.swift').read_text()
    cleanup = (source / 'submodules/JerkgramCore/Sources/JerkgramRetention.swift').read_text().split('public static func applyCleanup(', 1)[1]
    assert 'public static func validateManifestVersion(' in archive
    assert 'public static func validateAccountPayloads(' in archive
    public_flow = flow.split('public func jerkgramPresentArchiveImport(', 1)[1].split('private func jerkgramPresentArchiveImportPicker(', 1)[0]
    assert public_flow.index('validateManifestVersion(manifest)') < public_flow.index('var payloads:')
    assert public_flow.index('validateAccountPayloads(') < public_flow.index('Queue.mainQueue().async')
    assert 'try JerkgramRetentionRuntime.save(retention)' not in public_flow
    assert 'incomingRetention: [accountPeerId: retention]' in public_flow
    assert cleanup.index('eventStore.replaceAtomically') < cleanup.index('FileManager.default.removeItem')
    assert 'retainedMediaPaths.contains' in cleanup


def patch_checks(predecessor, run_native=True):
    stage = 'settings2-storage-safety'
    values = stages.manifest(stage)
    patch = ROOT / 'patches' / (stage + '.patch')
    with tempfile.TemporaryDirectory(prefix='settings2-storage-stage-') as temporary:
        source = Path(temporary)
        for name in values['owners']:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(predecessor / name, target)
        stages.apply_stage(source, stage)
        stages.apply_stage(source, stage)
        stages.verify_stage(source, stage)
        source_contract(source)
        if run_native:
            native(source, predecessor)
        subprocess.run(['git', 'apply', '--reverse', str(patch)], cwd=source, check=True)
        for name, row in values['owners'].items():
            assert stages.digest((source / name).read_bytes()) == row['before_sha256']
        name = next(iter(values['owners']))
        with (source / name).open('ab') as stream:
            stream.write(b'\n// deliberately changed parent\n')
        snapshot = {name: (source / name).read_bytes() for name in values['owners']}
        try:
            stages.apply_stage(source, stage)
        except RuntimeError:
            pass
        else:
            raise AssertionError('changed parent accepted')
        assert snapshot == {name: (source / name).read_bytes() for name in values['owners']}
    print('PASS exact patch apply/reapply/reverse/changed-parent refusal')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=ROOT / 'work/swiftgram-src', help='Exact source predecessor, read only; patch is applied only in temporary copies')
    parser.add_argument('--native-only', action='store_true')
    parser.add_argument('--contract-only', action='store_true')
    args = parser.parse_args()
    if args.native_only:
        patch_checks(args.source)
    elif args.contract_only:
        source_contract(args.source)
    else:
        patch_checks(args.source)
