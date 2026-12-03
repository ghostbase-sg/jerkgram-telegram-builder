"""One exact, reviewed source projection on Official Telegram 13.5."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'patches/settings2-13.5'
PIN = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def verify(source, final, *, packaged_api=False):
    manifest = json.loads((BASE / 'manifest.json').read_text())
    if manifest['upstream_sha'] != PIN or digest(BASE / 'candidate.patch') != manifest['patch_sha256']:
        raise RuntimeError('Settings2 13.5 source projection identity changed')
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip() != PIN:
        raise RuntimeError('Expected genuine official Telegram 13.5 checkout')
    if json.loads((source / 'versions.json').read_text())['app'] != '13.5':
        raise RuntimeError('Wrong official base version')
    for name, row in manifest['owners'].items():
        path = Path(name)
        if path.is_absolute() or '..' in path.parts or '.git' in path.parts:
            raise RuntimeError('Invalid source owner ' + name)
        expected = row['after_sha256' if final else 'before_sha256']
        actual = digest(source / path)
        if final and packaged_api:
            from settings2_phase1 import CONFIG_OWNER, verify_overlay
            if name == CONFIG_OWNER:
                actual = hashlib.sha256(verify_overlay(source / path)).hexdigest()
        if actual != expected:
            raise RuntimeError('Unexpected source owner ' + name)
    if final:
        identity = (source / 'submodules/TelegramPresentationData/Sources/JerkgramStrings.swift').read_text()
        for value in ('displayVersion = "1.3.0 beta 1"', 'technicalVersion = "1.3.0-beta.1"', 'build = "190"', 'telegramBase = "13.5"'):
            if value not in identity:
                raise RuntimeError('Wrong Build190 identity ' + value)
        if 'static let productionTransportEnabled = true' not in (source / 'submodules/TelegramUI/Sources/JerkgramAnalyticsV3.swift').read_text():
            raise RuntimeError('Analytics delivery disabled')
    print(f'Build190 official 13.5 {"final" if final else "parent"} source owners verified: {len(manifest["owners"])}', flush=True)


def configure_synthetic_inputs(source):
    destination = source / 'build-input/configuration-repository'
    shutil.copytree(source / 'build-system/example-configuration', destination)
    (destination / 'MODULE.bazel').write_text('module(name = "build_configuration", version = "0.0.0")\n')
    variables = destination / 'variables.bzl'
    text = variables.read_text()
    for key, value in {
        'telegram_bundle_id': 'org.example.jerkgram.compatibility',
        'telegram_api_id': '0',
        'telegram_api_hash': '0' * 32,
        'telegram_team_id': '0' * 10,
    }.items():
        text, count = re.subn(rf'(?m)^{key}\s*=\s*"[^"\n]*"$', f'{key} = "{value}"', text)
        if count != 1:
            raise RuntimeError(f'Unexpected synthetic configuration owner {key}')
    text += '\ntelegram_bazel_path = "."\ntelegram_use_xcode_managed_codesigning = False\n'
    variables.write_text(text)


def materialize(source, *, synthetic=False, packaged_api=False):
    verify(source, False)
    patch = BASE / 'candidate.patch'
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=source, check=True)
    subprocess.run(['git', 'apply', '--whitespace=nowarn', str(patch)], cwd=source, check=True)
    verify(source, True)
    if synthetic:
        configure_synthetic_inputs(source)
        return
    if packaged_api:
        from settings2_phase1 import public_inputs
        public_inputs(source)
        return
    from configure_jg13 import configure_build_inputs
    from settings2_release import configuration
    configure_build_inputs(source, configuration())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT / 'work/swiftgram-src')
    parser.add_argument('--verify', action='store_true')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--packaged-api', action='store_true')
    modes.add_argument('--synthetic', action='store_true', help='Use public dummy inputs for the compiler-only job')
    args = parser.parse_args()
    if args.verify:
        verify(args.source_root, True, packaged_api=args.packaged_api)
    else:
        materialize(args.source_root, synthetic=args.synthetic, packaged_api=args.packaged_api)
