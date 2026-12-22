"""Make signing room on this disposable hosted macOS compile VM only."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

GIB = 1 << 30
# 217 has 34.62 GiB of payload. Allow up to 36 GiB on disk. Check free blocks again after restoring it.
# 213-215 consumed up to 13.7 GiB after restore. Leave >3 GiB for variance,
# the streaming index and the existing 2 GiB reserve.
POST_RESTORE = 17 * GIB
MINIMUM = 53 * GIB
TARGET = 55 * GIB
DEVELOPER = Path('/Applications/Xcode_27.1.app/Contents/Developer')
UNUSED = ('Xcode_27.3_Release_Candidate.app', 'Xcode_27.2.app', 'Xcode_27.app')


def prepare(env, free, protected, eligible, discard):
    if (env.get('GITHUB_ACTIONS') != 'true' or env.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or env.get('RUNNER_OS') != 'macOS' or env.get('GITHUB_JOB') != 'compile'
            or env.get('GITHUB_REPOSITORY') != 'ghostbase-sg/jerkgram-telegram-builder'
            or env.get('GITHUB_REF') != 'refs/heads/codex/winter-218'
            or env.get('DEVELOPER_DIR') != str(DEVELOPER)):
        raise RuntimeError('Expected the dedicated hosted Build 218 compile job')
    print('Free bytes before full cache restore:', free(), flush=True)
    for name in UNUSED:
        if free() >= TARGET:
            break
        app = Path('/Applications') / name
        if app in protected or not eligible(app):
            continue
        discard(app)
        print('Released unused hosted toolchain', name, 'free bytes:', free(), flush=True)
    if free() < MINIMUM:
        raise RuntimeError('Not enough room for the full cache, compilation and signing')


def check_restored(free):
    print(f'After full AC/CAS restore: free={free} required={POST_RESTORE}', flush=True)
    if free < POST_RESTORE:
        raise RuntimeError('Insufficient space for compilation, signing and full cache publication')


if __name__ == '__main__':
    if sys.argv[1:] == ['--after-restore']:
        check_restored(shutil.disk_usage(os.environ['RUNNER_TEMP']).free)
        sys.exit(0)
    if len(sys.argv) != 1:
        sys.exit('Unexpected runner space arguments')
    selected = subprocess.check_output(['xcode-select', '-p'], text=True).strip()
    protected = {DEVELOPER.resolve(strict=True).parents[1], Path(selected).resolve(strict=True).parents[1],
                 Path('/Applications/Xcode.app').resolve()}
    prepare(os.environ, lambda: shutil.disk_usage(os.environ['RUNNER_TEMP']).free,
            protected, lambda p: p.is_dir() and not p.is_symlink() and p.resolve() == p,
            lambda p: subprocess.run(['sudo', '-n', '/bin/rm', '-rf', str(p)], check=True))
