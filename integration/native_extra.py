"""Additional Build203 XCTest owners in the isolated Apple lane only."""
import ast
import json
from pathlib import Path
import re
import shutil
import subprocess

SETTINGS = 'SettingsModel'
KEYBOARD = 'HostedKeyboard'
RECOVERY = 'PostboxRecovery'
EXTRA = {
    # Diagnostic group, original Bazel suite and its declared runner.
    RECOVERY: ('PostboxTests', 'PostboxTestRunner'),
    'ProfileModel': ('ProfileModelTests', 'ProfileModelTestRunner'),
    'HorizontalTabsComponent': ('HorizontalTabsComponentTests', 'HorizontalTabsComponentTestRunner'),
    'UniversalMediaPlayer': ('UniversalMediaPlayerTests', 'UniversalMediaPlayerTestRunner'),
    KEYBOARD: ('DisplayAccessibilityTests', 'DisplayAccessibilityTestRunner'),
}
WINDOW_CLASSES = {'PeerInfoScrollVisibilityTests', 'CallProfilePresentationTests'}
HOSTED_UI = ('UI', 'UIWindows')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def simulator_capacity(free, verified):
    # 50515235426 reached all batches with this warm set. Larger layers
    # occupy the same volume as newly materialized outputs and test bundles.
    # Do not let an extra cached byte replace a byte of working space.
    return free + min(verified, 11_968_034_183) >= 32 * 1024**3


def release_checkout_metadata(env, source, pin):
    """Discard only prepare.py's disposable clone database after verification and cquery."""
    run, attempt = env['GITHUB_RUN_ID'], env['GITHUB_RUN_ATTEMPT']
    if (env['GITHUB_ACTIONS'] != 'true' or env['GITHUB_JOB'] != 'simulator'
            or not all(re.fullmatch(r'[1-9][0-9]*', value) for value in (run, attempt))
            or not re.fullmatch(r'[0-9a-f]{40}', pin)):
        raise ValueError('not an isolated simulator job')
    scratch = Path(env['RUNNER_TEMP']).resolve(strict=True) / f'jg2-campaign02-{run}-{attempt}'
    database = source / '.git'
    if (source != scratch / 'official' or database.resolve(strict=True) != database
            or Path(env['CAMPAIGN_SCRATCH']).resolve(strict=True) != scratch
            or Path(env['GITHUB_WORKSPACE']).resolve(strict=True).is_relative_to(source)
            or not (database / 'modules').is_dir() or (database / 'worktrees').exists()
            or (database / 'HEAD').read_text().strip() != pin):
        raise ValueError('unexpected simulator checkout')
    before = shutil.disk_usage(scratch).free
    shutil.rmtree(database)
    after = shutil.disk_usage(scratch).free
    print('Simulator scratch before and after releasing checkout metadata', before, after, flush=True)
    return dict(before=before, after=after)


def release_test_executables(scratch, batch, group):
    """Drop only local terminal binaries after the last filter and evidence capture."""
    if group in ('UI', 'HarnessAccountContextTests'):
        return 0
    root = scratch/'output/execroot/_main/bazel-out'
    if not root.is_dir() or root.resolve() != root:
        return 0
    removed = 0
    for label in batch:
        match = re.fullmatch(r'//([A-Za-z0-9_/]+):([A-Za-z0-9_]+(?:Tests|Checks))', label)
        require(match and not match[1].startswith('/'), 'unexpected simulator test target')
        package, name = match.groups()
        stem = name+'.__internal__.__test_bundle'
        for config in root.glob('ios_sim_arm64-dbg-*'):
            directory = config/'bin'/package
            for relative in (stem+'_bin', stem+'_lipobin', stem+'-intermediates/'+name,
                             stem+'_archive-root/'+name+'.xctest/'+name):
                path = directory/relative
                # Never follow an output link into the CAS or another target.
                if path.is_file() and path.resolve() == path:
                    try:
                        path.unlink()
                        removed += 1
                    except OSError as error:
                        print('Test product retained', group, error.errno, flush=True)
    return removed


def partitions(groups):
    """Keep the UIChecks target, run window owners in a separate process."""
    ui = groups['UI']
    windows = {name for name in ui if name.split('.')[0] in WINDOW_CLASSES}
    require({name.split('.')[0] for name in windows} == WINDOW_CLASSES and len(windows) == 4,
            'window test registry changed')
    require(ui - windows and 'UIWindows' not in groups, 'incomplete UI split')
    return dict(groups, UI=ui-windows, UIWindows=windows)


def join_windows(receipts, required):
    result = dict(receipts)
    for name in ('UIWindows', 'UI'):
        require(result.get(name) == sorted(required[name]), ('UI result missing or repeated', name))
    result['UI'] = sorted(result['UI'] + result.pop('UIWindows'))
    return result


def rule(text, kind, name):
    # These pinned BUILD files use the common Python/Starlark subset.
    # Refuse unknown syntax and repeated or computed test rule names.
    try:
        expressions = ast.parse(text).body
    except SyntaxError as error:
        raise ValueError('unsupported native test rule') from error
    matches = []
    for line in expressions:
        if not isinstance(line, ast.Expr) or not isinstance(line.value, ast.Call):
            continue
        call = line.value
        if not isinstance(call.func, ast.Name) or call.func.id != kind:
            continue
        names = [kw.value for kw in call.keywords if kw.arg == 'name']
        require(len(names)==1 and isinstance(names[0],ast.Constant), ('unknown rule name', kind))
        if names[0].value == name:
            matches.append(ast.get_source_segment(text,call))
    require(len(matches)==1 and text.count(matches[0])==1, ('ambiguous test rule', kind, name))
    return matches[0]


def overlays(source, libs, phone, version):
    """Use the declared XCTest suites with a runner scoped to the CI device."""
    targets = {}
    for group, (suite, runner) in EXTRA.items():
        package, library = libs[group][2:].split(':')
        require(library == suite+'Lib' and re.fullmatch(r'\d+(?:\.\d+)+',version), group)
        build = source/package/'BUILD'
        overlay = source/package/'BUILD.bazel'
        original = build.read_text()
        # The accumulated Postbox overlay already contains the other test library.
        require(overlay.exists() == (group == RECOVERY), ('unregistered overlay',group))
        text = overlay.read_text() if overlay.exists() else original
        require(text.startswith(original), ('modified native rules', group))
        test = rule(original,'ios_unit_test',suite)
        require('runner = ":'+runner+'"' in test and '":'+library+'"' in test, group)
        old = rule(original,'ios_test_runner',runner)
        new = ('ios_test_runner(name='+json.dumps(runner)+', device_type='+json.dumps(phone)
               +', os_version='+json.dumps(version)+')')
        if group == KEYBOARD:
            require('test_host = ":DisplayAccessibilityTestHost"' in test
                    and 'pre_action = ":UninstallDisplayAccessibilityTestHost"' in old
                    and test.count('env = {"REUSE_GLOBAL_SIMULATOR": "1"}')==1, 'host or runner changed')
            # Never operate on a shared simulator, even for the pre-action.
            text = text.replace(test, test.replace('env = {"REUSE_GLOBAL_SIMULATOR": "1"}',
                                                  'env = {"STARTUP_TIMEOUT_SEC": "480"}'))
            # Use the same scene delegate and the host's single copy of Display
            # and AsyncDisplayKit. Expose only this test target to the overlay.
            text += ('\nalias(name="WindowTestHost", actual=":DisplayAccessibilityTestHost", '
                     'testonly=True, visibility=["//AccumulatedTests:__pkg__"])\n')
        else:
            require('pre_action' not in old and 'REUSE_GLOBAL_SIMULATOR' not in test, group)
        if group == RECOVERY:
            # The stock glob also selects every PostboxChecks source. Keep
            # those tests in their registered target and require this file once.
            lib = rule(original,'swift_library',library)
            glob = 'glob([\n        "Tests/**/*.swift",\n    ])'
            require(lib.count(glob)==1, 'Postbox test inputs changed')
            text = text.replace(lib,lib.replace(glob,'["Tests/SqliteValueBoxRecoveryPolicyTests.swift"]'))
        overlay.write_text(text.replace(old,new))
        targets[group] = '//'+package+':'+suite
    return targets


def settings_owners(proof, manifest):
    target = proof.TEST_LIBS[SETTINGS]
    package, _ = target[2:].split(':')
    owners = {target: {}, '//'+package+':SettingsModel': {}}
    for path, (kind, label) in proof.catalog().items():
        if (kind,label)==('test',SETTINGS):
            owners[target][path] = manifest['files'][path]
        elif kind=='swift' and label in owners:
            owners[label][path] = manifest['files'][path]
    require(all(owners.values()), 'missing SettingsModel compiler owner')
    return owners


def settings_run(proof, manifest, source, evidence, scratch, bazel, write):
    """Verify the macOS Settings v2 swift_test independently of the speech job."""
    target = proof.TEST_LIBS[SETTINGS]
    _, suite = target[2:].split(':')
    owners = settings_owners(proof, manifest)
    require(all(proof.artifacts.checksum(source/p)==sha for files in owners.values()
                                         for p,sha in files.items()), 'SettingsModel sources missing')
    required = (Path(__file__).parent/'settings-methods.txt').read_text().splitlines()
    require(len(required)==len(set(required))==17 and all(re.fullmatch(r'SettingsModelTests\.test\w+',v)
                                                         for v in required), 'SettingsModel registry')
    run = proof.bazel.invocation()
    name = 'settings-model'
    cmd = [str(bazel), '--nosystem_rc', '--nohome_rc', '--output_base='+str(scratch/'output'),
           'test', '-c', 'dbg', '--xcode_version=27.1', '--define=buildNumber=1',
           '--remote_cache=', '--remote_executor=', '--repository_cache=', '--jobs=6', '--local_test_jobs=1',
           '--@build_bazel_rules_swift//swift:copt=-enable-testing', '--test_output=all',
           '--nocache_test_results', '--test_timeout=600', '--test_filter='+suite,
           *proof.bazel.flags(run,scratch/(name+'.jsonl')), '--materialize_param_files',
           '--execution_log_compact_file='+str(scratch/(name+'.zst')), target]
    result = subprocess.run(cmd, cwd=source)
    write(evidence/(name+'-process.json'),dict(invocation=run, exit=result.returncode, targets=[target]))
    wrapper = target[2:].replace(':','/')
    for leaf in ('test.log','test.xml'):
        path = source/'bazel-testlogs'/wrapper/leaf
        if path.is_file():
            shutil.copyfile(path, evidence/(name+'-'+leaf))
    result.check_returncode()
    rows, receipt = proof.test_run(source,scratch,evidence,name,run,{target:name},owners)
    write(evidence/(name+'-actions.json'),rows)
    audit = proof.verify(rows, owners, model=True)
    module = proof.test_module(rows,target)
    require(module == wrapper.replace('/','_'), 'SettingsModel test module changed')
    tested = proof.receipts.apple(suite,evidence/(name+'-test.log'),evidence/(name+'-test.xml'),required,
                                  module=module, wrapper=wrapper,swift_suite=(module,suite))
    write(evidence/(name+'.json'),dict(head=manifest['head'],target=target,exit=0,
                                      run=receipt,audit=audit,tested=tested))


def diagnostic_body(raw):
    """Apple crash files can be one JSON object or a header and a payload."""
    text = raw.strip()
    header, end = json.JSONDecoder().raw_decode(text)
    if not isinstance(header, dict):
        raise ValueError('invalid report header')
    if not text[end:].strip():
        return header
    require('procName' not in header and 'threads' not in header, 'ambiguous report')
    body = json.loads(text[end:])
    require(isinstance(body, dict), 'invalid report body')
    return body


def crashes(device, began, processes, trace):
    """Best-effort hints, never used to certify a test or uploaded as raw IPS."""
    import time
    home = Path.home()/'Library'
    roots = (home/'Logs/DiagnosticReports',home/'Developer/CoreSimulator/Devices'/device/'data/Library/Logs/DiagnosticReports')
    prefixes = tuple(p+separator for p in processes for separator in ('-', '_'))
    for cycle in range(6):
        result = dict(reports=[], unreadable=0, unmatched=0)
        for root in roots:
            for path in root.glob('*.ips'):
                if not path.name.startswith(prefixes) or path.is_symlink():
                    continue
                try:
                    stat = path.stat()
                    if stat.st_mtime < began or stat.st_size > 16*1024**2 or not path.is_file():
                        continue
                    body = diagnostic_body(path.read_text())
                    data = trace(body)
                    if data is None:
                        result['unmatched'] += 1
                    elif data not in result['reports']:
                        result['reports'].append(data)
                except (KeyError, ValueError, TypeError, IndexError, AttributeError, OSError):
                    result['unreadable'] += 1
        if result['reports'] or cycle==5:
            return result
        time.sleep(2)
