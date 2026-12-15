"""Prepare unsigned plist copies or audit a staged app / read-only package. Never sign or package."""
import argparse
import json
import plistlib
import re
import hashlib
import stat
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath

BASE = json.loads((Path(__file__).resolve().parents[2] / 'versions.json').read_text())['app']
DISPLAY = 'JerkgramProductDisplayVersion'
TECHNICAL = 'JerkgramProductTechnicalVersion'
SCHEMA = 'JerkgramReleaseMetadataVersion'


def identity(info, *, display, technical, build):
    if (not display or display.strip() != display or not display.isprintable()
            or '$(' in display or '${' in display
            or not re.fullmatch(r'[0-9]+(?:\.[0-9]+){0,2}', technical)
            or not re.fullmatch(r'[0-9]+', build)):
        raise ValueError('invalid release identity')
    kind = info.get('CFBundlePackageType')
    if kind not in ('APPL', 'XPC!', 'FMWK'):
        raise ValueError('not a supported executable bundle')
    result = dict(info, CFBundleShortVersionString=BASE, CFBundleVersion=build)
    if kind == 'APPL':
        if type(info.get(SCHEMA)) is not int or info[SCHEMA] != 1:
            raise ValueError('missing application template marker')
        result.update({DISPLAY: display, TECHNICAL: technical})
    elif any(k in info for k in (DISPLAY, TECHNICAL, SCHEMA)):
        raise ValueError('application metadata on an extension or framework')
    return result



# Telegram/BUILD ios_application, extension and framework bundle_id declarations.
FRAMEWORKS = ('MtProtoKit', 'SwiftSignalKit', 'Postbox', 'TelegramCore', 'TelegramUI', 'WidgetRuntimeFramework')
EXTENSIONS = ('Share', 'NotificationContent', 'NotificationService', 'SiriIntents', 'Widget', 'BroadcastUpload')
KINDS = {'.app': 'APPL', '.appex': 'XPC!', '.framework': 'FMWK'}
MAX_PLIST = 4 * 1024**2


def member_key(name):
    """Conservative comparison for case- and normalization-insensitive volumes."""
    return unicodedata.normalize('NFC', name.casefold())


def audit(files, read, *, bundle_id, display, technical, build, widget_runtime=False, watch=False):
    """Validate every declared executable, including missing plist/executable pairs."""
    if not re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+', bundle_id):
        raise ValueError('missing or malformed host bundle ID')
    expected = {bundle_id: 'APPL'}
    for suffix in FRAMEWORKS:
        expected[bundle_id+'.'+suffix] = 'FMWK'
    for suffix in EXTENSIONS + (('WidgetRuntime',) if widget_runtime else ()):
        expected[bundle_id+'.'+suffix] = 'XPC!'
    if watch:
        expected[bundle_id+'.watchkitapp'] = 'APPL'
    paths = set()
    folded = set()
    bundles = set()
    for name in files:
        path = PurePosixPath(name)
        if not path.parts or path.parts[0] != 'Payload':
            continue
        key = member_key(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name or str(path) != name or key in folded:
            raise ValueError('ambiguous package member')
        paths.add(path)
        folded.add(key)
        for parent in path.parents:
            if parent.suffix in KINDS:
                bundles.add(parent)
    roots = [p for p in bundles if len(p.parts) == 2 and p.suffix == '.app']
    if len(roots) != 1:
        raise ValueError('expected one Payload application')
    root, = roots
    result = {}
    for folder in sorted(bundles):
        if folder != root and root not in folder.parents:
            raise ValueError('executable outside host')
        path = folder/'Info.plist'
        if path not in paths:
            raise ValueError(f'missing {path}')
        raw = read(str(path))
        if not 0 < len(raw) <= MAX_PLIST:
            raise ValueError(f'bad plist size at {path}')
        info = plistlib.loads(raw)
        if not isinstance(info, dict):
            raise ValueError(f'invalid plist at {path}')
        identifier = info.get('CFBundleIdentifier')
        kind = KINDS[folder.suffix]
        if (not isinstance(identifier, str) or identifier in result or expected.get(identifier) != kind
                or info.get('CFBundlePackageType') != kind or (folder == root) != (identifier == bundle_id)):
            raise ValueError(f'unexpected bundle at {folder}')
        if folder != root:
            # Telegram/BUILD embeds these directly in the host. A copy in
            # Resources can have identical metadata but cannot fill that slot.
            container = {'FMWK': 'Frameworks', 'XPC!': 'PlugIns', 'APPL': 'Watch'}[kind]
            if identifier == bundle_id+'.WidgetRuntime':
                container = 'Extensions'
            if folder.parent != root/container:
                raise ValueError(f'misplaced bundle at {folder}')
        binary = info.get('CFBundleExecutable')
        if (not isinstance(binary, str) or not binary or binary in ('.','..','Info.plist')
                or '/' in binary or '$' in binary or folder/binary not in paths):
            raise ValueError(f'missing executable at {folder}')
        if folder == root:
            if info != identity(info, display=display, technical=technical, build=build):
                raise ValueError('incorrect product metadata')
        else:
            if any(k in info for k in (DISPLAY, TECHNICAL, SCHEMA)):
                raise ValueError(f'host-only metadata at {folder}')
            if kind == 'APPL' and info.get('WKCompanionAppBundleIdentifier') != bundle_id:
                raise ValueError('wrong watch companion')
        if info.get('CFBundleShortVersionString') != BASE or info.get('CFBundleVersion') != build:
            raise ValueError(f'base or build mismatch at {folder}')
        result[identifier] = dict(kind=kind, executable=binary, plist=str(path), sha256=hashlib.sha256(raw).hexdigest())
    if set(result) != set(expected):
        raise ValueError(f'missing bundles: {sorted(expected.keys()-result.keys())}')
    return dict(display=display, technical=technical, telegram=BASE, build=build, bundles=result)


def check_package(source, **options):
    if source.is_symlink():
        raise ValueError('expected a local package')
    if source.is_dir() and source.suffix == '.app':
        files = {}
        seen = set()
        for item in source.rglob('*'):
            member = member_key(item.relative_to(source.parent).as_posix())
            if member in seen:
                raise ValueError('ambiguous package member')
            seen.add(member)
            if item.is_symlink():
                raise ValueError('unexpected symbolic link')
            if item.is_file() and item.stat().st_size:
                files['Payload/'+item.relative_to(source.parent).as_posix()] = item
        def read(name):
            with files[name].open('rb') as stream:
                return stream.read(MAX_PLIST+1)
        return audit(files, read, **options)
    with zipfile.ZipFile(source) as package:
        names = []
        seen = set()
        for item in package.infolist():
            member = member_key(item.filename.rstrip('/'))
            if member in seen:
                raise ValueError('ambiguous package member')
            seen.add(member)
            file_type = stat.S_IFMT(item.external_attr >> 16)
            if (item.orig_filename != item.filename or item.flag_bits & 1
                    or file_type not in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG)):
                raise ValueError('unverifiable member')
            if item.is_dir():
                continue
            if item.file_size:
                names.append(item.filename)
            elif item.filename.startswith('Payload/') and item.filename.endswith('/Info.plist'):
                raise ValueError('empty plist')
        def read(name):
            if package.getinfo(name).file_size > MAX_PLIST:
                raise ValueError('unexpected plist size')
            with package.open(name) as stream:
                return stream.read(MAX_PLIST+1)
        return audit(names, read, **options)


def compare_package(staged, packaged, **options):
    """Compare final staging tree to its archive. Plist bytes must be identical."""
    if not staged.is_dir() or staged.suffix != '.app' or not packaged.is_file():
        raise ValueError('expected a staged .app and a packaged archive')
    before = check_package(staged, **options)
    after = check_package(packaged, **options)
    changed = sorted(key for key in before['bundles'].keys() | after['bundles'].keys()
                     if before['bundles'].get(key) != after['bundles'].get(key))
    if changed:
        raise ValueError('staged metadata differs for ' + ', '.join(changed))
    return dict(after, staged_metadata_match=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plist', type=Path)
    for key in ('display', 'technical', 'build'):
        parser.add_argument('--'+key, required=True)
    parser.add_argument('--output', type=Path, help='New unsigned plist. Omit to validate only.')
    parser.add_argument('--bundle-id', help='Audit the complete staged .app or packaged archive for this host ID')
    parser.add_argument('--compare-staged', type=Path, help='Require identical final staged and archived plist bytes and placement')
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--widget-runtime', action='store_true')
    args = parser.parse_args()
    if args.bundle_id is not None:
        if args.output:
            parser.error('package audit is read-only')
        options = dict(bundle_id=args.bundle_id, display=args.display, technical=args.technical,
                       build=args.build, watch=args.watch, widget_runtime=args.widget_runtime)
        report = (compare_package(args.compare_staged, args.plist, **options) if args.compare_staged
                  else check_package(args.plist, **options))
        print(json.dumps(report, indent=2))
        return
    if args.watch or args.widget_runtime or args.compare_staged:
        parser.error('--bundle-id is required for a package')
    with args.plist.open('rb') as stream:
        raw = stream.read(MAX_PLIST+1)
    if not 0 < len(raw) <= MAX_PLIST:
        parser.error('bad plist size')
    info = plistlib.loads(raw)
    expected = identity(info, display=args.display, technical=args.technical, build=args.build)
    if args.output is None:
        if info != expected:
            parser.error('bundle identity mismatch')
    else:
        fmt = plistlib.FMT_BINARY if raw.startswith(b'bplist') else plistlib.FMT_XML
        data = plistlib.dumps(expected, fmt=fmt, sort_keys=False)
        if plistlib.loads(data) != expected:
            raise ValueError('metadata round trip failed')
        with args.output.open('xb') as f:
            f.write(data)


if __name__ == '__main__':
    main()
