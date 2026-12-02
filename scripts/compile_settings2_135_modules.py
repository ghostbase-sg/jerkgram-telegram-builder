"""Compile the affected libraries on macOS and record each target result in Bazel's event log."""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess

from materialize_settings2_135 import BASE, verify
from settings2_release import configuration

LIBRARIES = {'swift_library', 'objc_library', 'cc_library', 'swift_c_module'}
SOURCES = {'.swift', '.h', '.m', '.mm', '.c', '.cc', '.cpp'}


def owner_packages(source, owners):
    packages = set()
    for name in owners:
        path = Path(name)
        if path.suffix not in SOURCES:
            continue
        for parent in path.parents:
            if any((source / parent / build).is_file() for build in ('BUILD', 'BUILD.bazel')):
                packages.add(str(parent) if parent != Path('.') else '')
                break
        else:
            raise RuntimeError(f'No Bazel package for changed source {name}')
    return packages


def select_targets(query, packages):
    targets = set()
    covered = set()
    for line in query.splitlines():
        match = re.fullmatch(r'(\w+) rule (//[^:]*:[^\s]+)', line)
        if not match or match[1] not in LIBRARIES:
            continue
        package = match[2][2:].split(':', 1)[0]
        if package in packages:
            targets.add(match[2])
            covered.add(package)
    if missing := packages - covered:
        raise RuntimeError(f'No library target in Telegram graph for {sorted(missing)}')
    return sorted(targets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--events', type=Path, required=True)
    parser.add_argument('--bazel', default='bazelisk')
    args = parser.parse_args()
    if platform.system() != 'Darwin':
        raise RuntimeError('iOS module verification requires macOS and Xcode 27.1')
    source = args.source_root.resolve()
    verify(source, True)
    owners = json.loads((BASE / 'manifest.json').read_text())['owners']
    packages = owner_packages(source, owners)
    graph = subprocess.check_output(
        [args.bazel, 'query', '--output=label_kind', 'deps(//Telegram:Telegram)'],
        cwd=source, text=True,
    )
    targets = select_targets(graph, packages)
    print(f'Compiling {len(targets)} libraries from {len(packages)} changed Bazel packages', flush=True)
    build_number = configuration()['build_number']
    flags = [
        '-c', 'opt', '--ios_minimum_os=15.0', '--xcode_version=27.1',
        '--cpu=ios_arm64', '--ios_multi_cpus=arm64',
        '--platforms=@build_bazel_apple_support//platforms:ios_arm64',
        '--check_direct_dependencies=off', '--features=disable_legacy_signing',
        '--//Telegram:disableExtensions=false', '--//Telegram:disableProvisioningProfiles=true',
        f'--define=buildNumber={build_number}',
    ]
    # Detect visibility and other analysis errors before scheduling compiler actions.
    subprocess.run([args.bazel, 'build', *flags, '--nobuild', '--nokeep_going', *targets], cwd=source, check=True)
    print('Affected target analysis passed. Starting compilation.', flush=True)
    subprocess.run([
        args.bazel, 'build', *flags, '--keep_going',
        f'--build_event_json_file={args.events.resolve()}', *targets,
    ], cwd=source, check=True)


if __name__ == '__main__':
    main()
