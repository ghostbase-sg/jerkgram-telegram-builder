"""Make signing room on this disposable hosted macOS compile VM only."""
import os
from pathlib import Path
import shutil
import subprocess

GIB = 1 << 30
# A full seed occupies ~29 GiB. Bazel intermediates, the archive root and
# the next inventory need an additional 18 GiB plus operating headroom.
MINIMUM = 50 * GIB
TARGET = 54 * GIB
DEVELOPER = Path('/Applications/Xcode_27.1.app/Contents/Developer')
UNUSED = ('Xcode_27.3_Release_Candidate.app', 'Xcode_27.2.app', 'Xcode_27.app')


def prepare(env, free, protected, eligible, discard):
    if (env.get('GITHUB_ACTIONS') != 'true' or env.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or env.get('RUNNER_OS') != 'macOS' or env.get('GITHUB_JOB') != 'compile'
            or env.get('GITHUB_REPOSITORY') != 'ghostbase-sg/jerkgram-telegram-builder'
            or env.get('GITHUB_REF') != 'refs/heads/codex/winter-212'
            or env.get('DEVELOPER_DIR') != str(DEVELOPER)):
        raise RuntimeError('Expected the dedicated hosted Build 212 compile job')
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


if __name__ == '__main__':
    selected = subprocess.check_output(['xcode-select', '-p'], text=True).strip()
    protected = {DEVELOPER.resolve(strict=True).parents[1], Path(selected).resolve(strict=True).parents[1],
                 Path('/Applications/Xcode.app').resolve()}
    prepare(os.environ, lambda: shutil.disk_usage(os.environ['RUNNER_TEMP']).free,
            protected, lambda p: p.is_dir() and not p.is_symlink() and p.resolve() == p,
            lambda p: subprocess.run(['sudo', '-n', '/bin/rm', '-rf', str(p)], check=True))
