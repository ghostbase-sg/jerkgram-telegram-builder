"""Compile the affected libraries on macOS and record each target result in Bazel's event log."""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import xml.etree.ElementTree as ET

from materialize_settings2_135 import BASE, verify
from settings2_release import configuration

LIBRARIES = {'swift_library', 'objc_library', 'cc_library', 'swift_c_module', 'apple_static_xcframework_import'}
SOURCES = {'.swift', '.h', '.m', '.mm', '.c', '.cc', '.cpp'}

# Test owners are verified in their real test suites, not required to be
# transitively linked into the shipped application.
TEST_PACKAGES = {
    'submodules/Display': ('DisplayTestsLib', 'DisplayTests'),
    'submodules/LegacyMediaPickerUI': ('LegacyMediaPickerUITestsLib', 'LegacyMediaPickerUITests'),
    'submodules/Postbox': ('PostboxTestsLib', 'PostboxTests'),
    'submodules/TelegramCore': ('TelegramCoreTestsLib', 'TelegramCoreTests'),
    'submodules/TelegramUI/Components/PeerInfo/ProfileModel': ('ProfileModelTestsLib', 'ProfileModelTests'),
}
RESOURCE_OWNERS = {
    'submodules/TelegramUI/Resources/SGNY.xcassets/SGSnowflake.imageset/SGSnowflake.png': '//submodules/TelegramUI:TelegramUIResources',
    'third-party/recaptcha/BUILD': '//third-party/recaptcha:RecaptchaEnterprisePrivacyBundle',
    'third-party/webrtc/absl/BUILD': '//third-party/webrtc/absl:AbseilPrivacyBundle',
}


TRIO_FILES = {'submodules/TelegramUI/Resources/' + name for name in (
    'JGTrio1-chime-Ambient-Bow.tgs',
    'JGTrio1-chime-Ambient-Glint.tgs',
    'JGTrio1-chime-Ambient-Swing.tgs',
    'JGTrio1-chime-Entry.tgs',
    'JGTrio1-chime-Hide.tgs',
    'JGTrio1-chime-Idle.tgs',
    'JGTrio1-chime-Poster.png',
    'JGTrio1-chime-Restore.tgs',
    'JGTrio1-chime-Tap-Glide.tgs',
    'JGTrio1-chime-Tap-Spring.tgs',
    'JGTrio1-chime-Tap.tgs',
    'JGTrio1-frost-Ambient-Drift.tgs',
    'JGTrio1-frost-Ambient-Flurry.tgs',
    'JGTrio1-frost-Ambient-Glaze.tgs',
    'JGTrio1-frost-Entry.tgs',
    'JGTrio1-frost-Hide.tgs',
    'JGTrio1-frost-Idle.tgs',
    'JGTrio1-frost-Poster.png',
    'JGTrio1-frost-Restore.tgs',
    'JGTrio1-frost-Tap-Slide.tgs',
    'JGTrio1-frost-Tap-Vortex.tgs',
    'JGTrio1-frost-Tap.tgs',
    'JGTrio1-pole-Ambient-Bloom.tgs',
    'JGTrio1-pole-Ambient-Light.tgs',
    'JGTrio1-pole-Ambient-Stars.tgs',
    'JGTrio1-pole-Entry.tgs',
    'JGTrio1-pole-Hide.tgs',
    'JGTrio1-pole-Idle.tgs',
    'JGTrio1-pole-Poster.png',
    'JGTrio1-pole-Restore.tgs',
    'JGTrio1-pole-Tap-Burst.tgs',
    'JGTrio1-pole-Tap-Orbit.tgs',
    'JGTrio1-pole-Tap.tgs',
)}
EXCLUSIVE_FILES = {'submodules/TelegramUI/Resources/' + row['bundleName']
                   for row in json.loads((BASE / 'trio/resources.json').read_bytes())['runtime']}
DECORATION_FILES = TRIO_FILES | EXCLUSIVE_FILES
RESOURCE_OWNERS.update(dict.fromkeys(DECORATION_FILES, '//submodules/TelegramUI:TelegramUIResources'))


def split_test_owners(owners):
    product, tests = {}, {}
    for name, digest in owners.items():
        if '/Tests/' not in name:
            product[name] = digest
            continue
        package, path = name.split('/Tests/', 1)
        if package not in TEST_PACKAGES or not path.endswith('.swift'):
            raise RuntimeError(f'Unknown test owner {name}; review its target')
        library, suite = TEST_PACKAGES[package]
        tests[f'//{package}:Tests/{path}'] = (f'//{package}:{library}', f'//{package}:{suite}')
    return product, tests


def verify_test_owners(source, bazel, tests):
    covered = {}
    groups = {}
    for label, pair in tests.items():
        groups.setdefault(pair, set()).add(label)
    for (library, suite), expected in groups.items():
        for expr, required in ((f'labels(srcs, {library})', expected),
                               (f'deps({suite})', expected | {library, suite})):
            output = subprocess.check_output([bazel, 'query', '--output=label', expr], cwd=source, text=True)
            if missing := required - set(output.splitlines()):
                raise RuntimeError(f'Missing test target coverage in {expr}: {sorted(missing)}')
        for label in sorted(expected):
            covered[label] = {'library': library, 'suite': suite}
    return covered


def resource_targets(owners):
    return {label for owner, label in RESOURCE_OWNERS.items() if owner in owners}


def owner_packages(source, owners):
    packages = set()
    sources = set()
    for name in owners:
        path = Path(name)
        if path.name in ('BUILD', 'BUILD.bazel'):
            packages.add(str(path.parent) if path.parent != Path('.') else '')
            continue
        if path.suffix not in SOURCES:
            continue
        for parent in path.parents:
            if any((source / parent / build).is_file() for build in ('BUILD', 'BUILD.bazel')):
                package = str(parent) if parent != Path('.') else ''
                packages.add(package)
                sources.add(f'//{package}:{path.relative_to(parent)}')
                break
        else:
            raise RuntimeError(f'No Bazel package for changed source {name}')
    return packages, sources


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


def product_graph_targets(source, bazel, owners, *, with_libraries=False):
    def query(expression, output):
        return subprocess.check_output(
            [bazel, 'query', f'--output={output}', expression], cwd=source, text=True,
        )

    packages, source_labels = owner_packages(source, owners)
    product_graph = 'deps(//Telegram:Telegram)'
    owners_targets = select_targets(query(product_graph, 'label_kind'), packages)
    resources = resource_targets(owners)
    if DECORATION_FILES.intersection(owners):
        labels = set(query('labels(srcs, //submodules/TelegramUI:TelegramUIResources)', 'label').splitlines())
        required = {'//submodules/TelegramUI:Resources/' + Path(name).name for name in DECORATION_FILES}
        if not DECORATION_FILES.issubset(owners) or not required.issubset(labels):
            raise RuntimeError('Incomplete decoration payload in manifest or TelegramUIResources')
    if resources:
        missing_resources = resources - set(query(product_graph, 'label').splitlines())
        if missing_resources:
            raise RuntimeError(f'No resource target coverage for {sorted(missing_resources)}')
    target_set = 'set(' + ' '.join(owners_targets) + ')'
    consumers = ET.fromstring(query(f'rdeps({product_graph}, {target_set})', 'xml'))
    by_label = {node.attrib['name']: node for node in consumers if 'name' in node.attrib}
    libraries = set(owners_targets) | {
        label for label, node in by_label.items()
        if label.startswith('//') and node.tag == 'rule' and node.attrib['class'] in LIBRARIES
    }
    # The unconfigured query includes this select branch even in an optimized build.
    libraries.discard('//Telegram:_LocalDebugOptions')
    rules = {label: [dep.attrib['name'] for dep in node.findall('rule-input')]
             for label, node in by_label.items()}
    # Building a downstream library already builds its dependencies. Use the outermost
    # library targets, so shared inputs are not also requested as standalone builds.
    reachable = set()
    pending = [dep for label in libraries for dep in rules.get(label, ())]
    while pending:
        label = pending.pop()
        if label not in reachable:
            reachable.add(label)
            pending.extend(rules.get(label, ()))
    targets = sorted(libraries - reachable)
    target_inputs = set(query('deps(set(' + ' '.join(targets) + '))', 'label').splitlines())
    missing = (source_labels | libraries) - target_inputs
    if missing:
        raise RuntimeError(f'No input target coverage for {sorted(missing)}')
    print(f'{len(source_labels)} changed code inputs covered in the product graph', flush=True)
    print(f'Compiling {len(targets)} root targets covering {len(libraries)} affected libraries, including {len(owners_targets)} libraries in {len(packages)} changed packages', flush=True)
    targets = sorted(set(targets) | resources)
    return (targets, libraries) if with_libraries else targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--events', type=Path, required=True)
    parser.add_argument('--bazel', default='bazelisk')
    parser.add_argument('--disk-cache', type=Path)
    parser.add_argument('--targets-file', type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != 'Darwin':
        raise RuntimeError('iOS module verification requires macOS and Xcode 27.1')
    source = args.source_root.resolve()
    verify(source, True)
    owners = json.loads((BASE / 'manifest.json').read_text())['owners']
    product, tests = split_test_owners(owners)
    verify_test_owners(source, args.bazel, tests)
    targets = product_graph_targets(source, args.bazel, product)
    args.targets_file.write_text('\n'.join(targets) + '\n')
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
    cache_flags = []
    if args.disk_cache is not None:
        cache_flags = [f'--disk_cache={args.disk_cache.resolve()}', '--experimental_disk_cache_gc_max_size=5G',
                       '--experimental_disk_cache_gc_idle_delay=10s']
    subprocess.run([
        args.bazel, 'build', *flags, *cache_flags, '--keep_going',
        f'--build_event_json_file={args.events.resolve()}', *targets,
    ], cwd=source, check=True)


if __name__ == '__main__':
    main()
