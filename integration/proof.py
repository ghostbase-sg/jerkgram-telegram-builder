"""Validate the pinned source/target/configuration pairs and actual XCTest receipts."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
import re
from hashlib import sha256
import subprocess
import sys
if __package__:
    from . import artifacts, bazel, driver, receipts, resources
else:
    import artifacts, bazel, driver, receipts, resources

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'campaign02'))
from compact import fields, first, varint

TEST_LIBS = {
    'HorizontalTabsComponent': '//submodules/TelegramUI/Components/HorizontalTabsComponent:HorizontalTabsComponentTestsLib',
    'HostedKeyboard': '//submodules/Display:DisplayAccessibilityTestsLib',
    'PostboxRecovery': '//submodules/Postbox:PostboxTestsLib',
    'ProfileModel': '//submodules/TelegramUI/Components/PeerInfo/ProfileModel:ProfileModelTestsLib',
    'SettingsModel': '//submodules/TelegramUI/Components/Settings/SettingsModel:SettingsModelTests',
    'UniversalMediaPlayer': '//submodules/MediaPlayer:UniversalMediaPlayerTestsLib',

    'Postbox': '//submodules/Postbox:PostboxChecksLib',
    'TelegramCore': '//submodules/TelegramCore:TelegramCoreChecksLib',
    'UI': '//AccumulatedTests:UIChecksLib',
    'Display': '//AccumulatedTests:DisplayChecksLib',
    'Widget': '//Telegram:WidgetExtensionTestsLib',
    'Harness': '//Tests/ComposerHarness:ComposerHarnessTestsLib',
    'Speech': '//submodules/TelegramUI/Components/Chat/ChatMessageItemCommon:ChatMessageItemCommonTestsLib',
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def catalog(root=HERE):
    rows = {}
    for line in (root / 'inputs.tsv').read_text().splitlines():
        kind, owner, path = line.split('\t')
        require(path not in rows and '..' not in Path(path).parts and not path.startswith('/'), path)
        require(kind in ('swift', 'objc', 'header', 'resource', 'graph', 'test', 'model', 'testhost'), kind)
        if kind == 'testhost':
            require(path == 'submodules/Display/TestHost/AccessibilityTestHost.swift' and
                    owner == '//submodules/Display:DisplayAccessibilityTestHostLib', path)
        elif kind == 'model':
            require(path.endswith('ChatInputDictationEngine/Tests/MessageTranscriberTests.swift') and owner == MODEL_TARGET, path)
        elif kind == 'test':
            require(owner in TEST_LIBS and path.endswith('.swift'), path)
        elif kind in ('swift', 'objc', 'header'):
            require(path.endswith({'swift': '.swift', 'objc': ('.m', '.c'), 'header': '.h'}[kind]), path)
            require(all(re.fullmatch(r'//[\w/.-]+:[\w.-]+', item) for item in owner.split(',')), owner)
        else:
            require(owner == '-' and (path.endswith('/BUILD') if kind == 'graph' else path.endswith(('.json', '.png', '.svg', '.strings', '.tgs'))), path)
        rows[path] = kind, owner
    return rows


def support(root=HERE):
    result = {}
    for line in (root / 'support.tsv').read_text().splitlines():
        digest, name = line.split('\t')
        require(name not in result and re.fullmatch('[a-f0-9]{64}', digest), name)
        result[name] = digest
    return result


HEADER_OWNERS = {'third-party/ZipArchive/Sources/SSZipArchive.m': [], 'third-party/ZipArchive/Sources/minizip/mz_compat.c': [], 'third-party/ZipArchive/Sources/minizip/mz_crypt.c': [], 'third-party/ZipArchive/Sources/minizip/mz_crypt_apple.c': [], 'third-party/ZipArchive/Sources/minizip/mz_strm_wzaes.c': [], 'third-party/ZipArchive/Sources/minizip/mz_zip.c': [], 'submodules/LegacyComponents/Sources/PGVideoMovie.m': [], 'submodules/LegacyComponents/Sources/TGMediaAssetsController.m': [], 'submodules/LegacyComponents/Sources/TGMediaEditingContext.m': ['submodules/LegacyComponents/PublicHeaders/LegacyComponents/TGMediaEditingContext.h'], 'submodules/LegacyComponents/Sources/TGMediaPickerGalleryInterfaceView.m': [], 'submodules/LegacyComponents/Sources/TGMediaPickerGalleryVideoItemView.m': ['submodules/LegacyComponents/PublicHeaders/LegacyComponents/TGMediaPickerGalleryVideoItemView.h'], 'submodules/LegacyComponents/Sources/TGVideoEditAdjustments.m': []}

def expected(manifest, simulator=False):
    listing = catalog()
    require(listing.keys() == manifest['files'].keys(), 'unreviewed paths')
    inputs = defaultdict(dict)
    for path, (kind, owners) in listing.items():
        if simulator and kind == 'test' and owners != 'SettingsModel':
            name = 'AccumulatedTests/' + Path(path).name if owners in ('UI', 'Display') else path
            inputs[TEST_LIBS[owners]][name] = manifest['files'][path]
        elif not simulator and kind in ('swift', 'header', 'objc'):
            for target in owners.split(','):
                inputs[target][path] = manifest['files'][path]
    if simulator:
        for path, digest in support().items():
            if path.startswith('Tests/'):
                inputs[TEST_LIBS['Harness']][path] = digest
            elif path.startswith('submodules/Postbox/'):
                inputs[TEST_LIBS['Postbox']][path] = digest
            else:
                inputs[TEST_LIBS['Display']]['AccumulatedTests/' + Path(path).name] = digest
        require(set(inputs) == set(TEST_LIBS.values()) - {TEST_LIBS['SettingsModel']}, 'missing XCTest group')
    else:
        owners = sorted(t for t, paths in inputs.items() if any(p.endswith('.swift') for p in paths))
        require(owners == manifest['targets'] == (HERE / 'owners.txt').read_text().splitlines(), 'owner drift')
    for label, files in inputs.items():
        require(files and all(re.fullmatch('[a-f0-9]{64}', value) for value in files.values()),
                ('invalid input digest', label))
    return dict(inputs)


def ids(values):
    for value in values:
        if isinstance(value, int):
            yield value
        else:
            stream = BytesIO(value)
            while (item := varint(stream)) is not None:
                yield item


def scalar(row, key, default=b''):
    values = row.get(key, [])
    require(len(values) <= 1 and (not values or type(values[0]) is type(default)), ('invalid scalar', key))
    return first(row, key, default)


def string(row, key):
    return scalar(row, key).decode()


def digest(row, key):
    value = fields(scalar(row, key))
    require(string(value, 3).lower().replace('-', '') in ('','sha256'), 'wrong digest algorithm')
    return string(value, 1)


def object_outputs(body, kinds, logged):
    objects = {}
    seen = set()
    for data in body[6]:
        item = fields(data)
        require(set(item) == {5}, 'invalid or missing declared output')
        key = scalar(item, 5, 0)
        require(kinds.get(key) in (3, 4, 5) and key not in seen, ('invalid output id', key))
        seen.add(key)
        if key in logged:
            name, detail = logged[key]
            require(name not in objects and kinds[key] == 3, ('ambiguous object output', name))
            objects[name] = detail
    require(objects, 'no object output')
    return objects


def runner(body, label, inputs, files, tests, ran, reported, archived_failures=None):
    # Bazel may run a second spawn under this mnemonic solely to generate XML.
    # In that case the first action has an invalid_output_path for test.xml.
    failure = (archived_failures or {}).get(label)
    wrapper = Path(body[1][0].decode()).name
    expected = failure if failure and wrapper == 'test-setup.sh' else 0
    require(label in tests and scalar(body, 9, 0) == expected
            and string(body, 10) in (('NON_ZERO_EXIT',) if expected else ('','SUCCESS'))
            and not scalar(body, 12, 0) and string(body, 11), ('failed or cached TestRunner', label))
    suffix = '/testlogs/' + label[2:].replace(':','/').lstrip('/') + '/'
    if wrapper == 'generate-xml.sh':
        if failure or len(body[1]) >= 5:
            require(len(body[1]) >= 5 and body[1][4].decode() == str(failure or 0), 'wrong XML generator status')
        require(label in ran and label not in reported and len(body[1]) >= 3, 'unexpected XML action')
        log, xml = (arg.decode() for arg in body[1][1:3])
        require(log.endswith(suffix+'test.log') and inputs.get(log) == tests[label]['test.log']
                and xml == log[:-3]+'xml', 'unrelated generated XML')
    else:
        require(wrapper == 'test-setup.sh' and label not in ran, 'wrong or repeated test action')
        ran.add(label)
    for output in body[6]:
        item = fields(output)
        require(set(item) in ({4},{5}), 'ambiguous test output')
        key = scalar(item, 5, 0)
        if key in files:
            path, value = files[key]
            leaf = Path(path).name
            require(path.endswith(suffix+leaf) and value == tests[label][leaf], 'test artifact digest mismatch')
            if leaf == 'test.xml':
                require(label not in reported, 'duplicate test XML')
                reported.add(label)


def events(stream, required, source, invocation=None, tests=None, *, action_keys=None, archived_failures=None):
    # Bazel 9.2 ExecLogEntry. Track ID kinds even for unrelated files so an
    # unknown, overwritten or wrong-kind reference can never authorize a path.
    wanted = {p for files in required.values() for p in files}
    records, kinds, logged, producers = {}, {}, {}, set()
    started = False
    test_files, ran, reported = {}, set(), set()
    host_target = MODEL_TARGET
    if tests and set(tests) == {TEST_LIBS['SettingsModel']}:
        host_target = TEST_LIBS['SettingsModel']
    host_wrapper = host_target[2:].replace(':','/')
    host_module = host_wrapper.replace('/','_')
    discovery_main = 'bazel-out/darwin_arm64-dbg/bin/' + host_wrapper + '_test_discovery_srcs/main.swift'
    discovery = None
    generated = False
    macro_directories = {}
    while (size := varint(stream)) is not None:
        require(0 < size <= 128 * 1024**2, 'oversize or empty event')
        data = stream.read(size)
        require(len(data) == size, 'truncated execution log')
        row = fields(data)
        key = scalar(row, 1, 0)
        members = [n for n in row if n != 1 and row[n]]
        require(len(members) == 1, 'ambiguous event kind')
        kind = members[0]
        body = fields(scalar(row, kind))
        if key:
            require(key not in kinds, ('duplicate id', key))
            kinds[key] = kind
        if kind == 2:
            require(not started and string(body, 1).lower().replace('-', '') == 'sha256', 'expected SHA-256 log')
            run_id = string(body, 4)
            require(re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', run_id)
                    and (invocation is None or run_id == invocation), 'wrong compact invocation')
            started = True
            continue
        require(started, 'missing invocation')
        if kind in (3, 4, 5, 6):
            require(key, 'missing input id')
        if kind in (3, 4, 5):
            path = string(body, 1)
            if kind == 4 and path.endswith('.macro-expansions'):
                macro_directories[key] = path
            if path.endswith(('.o', '.d')):
                logged[key] = (path, dict(sha256=digest(body, 2),
                               size=scalar(fields(scalar(body, 2)), 2, 0)) if kind == 3 else None)
        if kind == 3:
            if tests and path.endswith(('/test.log','/test.xml')) and '/testlogs/' in path:
                test_files[key] = (path, digest(body, 2))
            if key in test_files or path in wanted or path in (driver.SWIFT_WORKER, DISCOVERER, discovery_main) or path.startswith('bazel-out/') and (
                    path.endswith(('.params', '.rsp', '.filelist', '.swiftfilelist', '.json', '.yaml', '.yml', '.vfsoverlay')) or '.params-' in path):
                records[key] = {path: digest(body, 2)}
        elif kind == 6:
            values = {}
            for field, permitted in ((5, (3, 4, 5, 10)), (4, (6,))):
                for child in ids(body[field]):
                    require(child != key and kinds.get(child) in permitted, ('invalid input reference', key, child))
                    for path, value in records.get(child, {}).items():
                        require(values.setdefault(path, value) == value, ('conflicting input', path))
            if values:
                records[key] = values
        elif kind == 7:
            if action_keys is not None and 16 in body and not scalar(body,9,0) and string(body,10) in ('','SUCCESS'):
                # Packing hint only. The full log and all proof checks below
                # remain mandatory even on a previously verified cache hit.
                action_keys.add(digest(body,16))
            # A second producer is ambiguous even if it is outside the owner list.
            for output in body[6]:
                key = scalar(fields(output), 5, 0)
                if key in logged:
                    name = logged[key][0]
                    require(name not in producers, ('multiple producers', name))
                    producers.add(name)
            label = string(body, 7)
            if label.startswith(('@//', '@@//')):
                label = label.lstrip('@')
            mnemonic = string(body, 8)
            if tests is not None and mnemonic == 'TestRunner':
                runner(body, label, records.get(scalar(body, 4, 0),{}), test_files, tests, ran, reported, archived_failures)
            if label == host_target and label in required and mnemonic == 'SwiftTestDiscovery':
                tool = records.get(scalar(body, 4, 0),{}).get(DISCOVERER,'')
                require(tests and set(tests) == {label} and discovery is None and len(body[6]) == 1
                        and re.fullmatch('[a-f0-9]{64}',tool) and not scalar(body,9,0)
                        and string(body,10) in ('','SUCCESS') and string(body,11)
                        and [v.decode() for v in body[1]] == [DISCOVERER,'--objc-test-discovery','--main-output',discovery_main],
                        'unrecognized Swift test discovery')
                output = fields(body[6][0])
                discovery = records.get(scalar(output,5,0),{}).get(discovery_main,'')
                require(set(output)=={5} and re.fullmatch('[a-f0-9]{64}',discovery), 'missing discovery output')
            if label not in required or mnemonic not in ('SwiftCompile', 'CppCompile', 'ObjcCompile'):
                continue
            root = scalar(body, 4, 0)
            require(kinds.get(root) == 6, ('missing spawn inputs', label))
            inputs = records.get(root, {})
            files = required[label]
            args = [v.decode() for v in body[1]]
            directories = [macro_directories[out] for entry in body[6]
                           if (out := scalar(fields(entry),5,0)) in macro_directories]
            if not any(path in inputs and not path.endswith('.h') for path in files):
                # swift_test creates a second module on the same label. It
                # must consume only the discovery source and can never supply
                # evidence for any of the registered methods.
                if mnemonic == 'SwiftCompile' and label == host_target and discovery:
                    require(not generated and inputs.get(discovery_main)==discovery
                            and not scalar(body,9,0) and string(body,10) in ('','SUCCESS') and string(body,11),
                            'unbound test discovery driver')
                    helper = driver.parse(args,mnemonic,inputs,source,label,macro_outputs=directories)
                    require(helper['sources']==[discovery_main] and helper['mode']=='model'
                            and helper['module']==host_module+'__GeneratedTestDiscoveryRunner'
                            and len(helper['triples'])==1 and re.fullmatch(r'arm64-apple-macosx?\d+(?:\.\d+){1,2}',helper['triples'][0])
                            and set(helper['bindings'].values()) == {p for p in object_outputs(body,kinds,logged)
                                                                     if p.endswith('.o')},
                            'unexpected discovery compilation')
                    generated = True
                    continue
                # Native targets also compile unrelated siblings. A named
                # source without its file record must still fail closed.
                require(mnemonic != 'SwiftCompile' and not set(args).intersection(files), ('missing inputs', label))
                continue
            parsed = driver.parse(args, mnemonic, inputs, source, label, macro_outputs=directories)
            active = sorted(wanted.intersection(parsed['sources']))
            if not active:
                continue
            require(set(active) <= files.keys(), ('unregistered source owner', label, active))
            # Clang's environment can replace arguments even when argv is clean.
            for variable in body[2]:
                name = string(fields(variable), 1)
                require(name not in ('CCC_OVERRIDE_OPTIONS', 'CLANG_CONFIG_FILE',
                                     'DEPENDENCIES_OUTPUT', 'SUNPRO_DEPENDENCIES', 'SWIFT_DRIVER_SWIFT_FRONTEND_EXEC',
                                     'SWIFT_DRIVER_SWIFT_EXEC', 'SWIFT_DRIVER_EXTRA_FLAGS', 'SDKROOT_OVERRIDE'),
                        ('compiler override', name))
            outputs = {}
            if not scalar(body, 9, 0) and string(body, 10) in ('','SUCCESS'):
                materialized = object_outputs(body, kinds, logged)
                declared = {p:meta for p, meta in materialized.items() if p.endswith('.o')}
                dependencies = {p:meta for p, meta in materialized.items() if p.endswith('.d')}
                require(set(parsed['bindings'].values()) == declared.keys(), ('unmatched object outputs', label))
                for path in active:
                    name = parsed['bindings'][path]
                    if name not in outputs:
                        detail = declared[name]
                        version = artifacts.object_info(source, name, detail, parsed['triples'][0])
                        outputs[name] = dict(detail, **version)
                headers = HEADER_OWNERS.get(active[0], sorted(p for p in files if p.endswith('.h')))
                if headers or parsed['dependency']:
                    require(len(active) == 1 and mnemonic != 'SwiftCompile', 'ambiguous dependency owner')
                    parsed['dependency'] = artifacts.compiler_dependencies(
                        source, parsed['dependency'], dependencies, active[0], parsed['bindings'][active[0]], headers,
                        disk_hit=tests is None and scalar(body,12,0)==1 and string(body,11)=='disk cache hit'
                        and 16 in body)
                for path in files.keys() & inputs.keys():
                    require(artifacts.checksum(artifacts.regular(source, path)) == inputs[path],
                            ('materialized input mismatch', path))
            parsed['bindings'] = {p:parsed['bindings'][p] for p in active if p in parsed['bindings']}
            parsed['sources'] = active
            # Bazel 9.2 omits the remote action digest for standalone,
            # uncached spawns. Never present a record hash as a cache key.
            require(string(body,11) and scalar(body,12,0) in (0,1), 'missing runner or invalid cache flag')
            local = 16 not in body
            if local:
                require(tests and string(body,11) in ('local','worker','darwin-sandbox','sandboxed')
                        and not scalar(body,12,0), 'missing Bazel action digest')
            action = sha256(b'Bazel9.2 spawn\0' + scalar(row,kind)).hexdigest() if local else digest(body, 16)
            yield dict(target=label, mnemonic=mnemonic, digest=action, invocation=run_id,
                       identity='spawn' if local else 'bazel',
                       objects=outputs, command=sha256(b'\0'.join(body[1])).hexdigest(),
                       runner=string(body, 11), cache_hit=bool(scalar(body, 12, 0)),
                       exit=scalar(body, 9, 0), status=string(body, 10),
                       inputs={p: inputs[p] for p in files.keys() & inputs.keys()}, **parsed)
    require(started, 'empty execution log')
    require(not discovery or generated, 'uncompiled discovery entry point')
    require(tests is None or ran == reported == set(tests), 'missing test action or XML')


def read_actions(path, required, source, invocation=None, tests=None, *, action_keys=None, archived_failures=None):
    if archived_failures:
        require(tests and archived_failures.keys() < tests.keys()
                and all(type(n) is int and n>0 for n in archived_failures.values()), 'invalid failed archive')
    require(path.is_file(), 'missing compact log')
    with subprocess.Popen(['zstd', '-dc', str(path)], stdout=subprocess.PIPE) as proc:
        try:
            rows = list(events(proc.stdout, required, source, invocation, tests, action_keys=action_keys,
                               archived_failures=archived_failures))
        finally:
            proc.stdout.close()
        require(proc.wait() == 0, 'bad compact log')
    return rows


def verify(rows, required, simulator=False, model=False):
    """Check coverage of extracted bindings. This alone cannot establish provenance.

    Live gates always use events() on compact bytes, including replay_build()
    and test_run(). Never promote a saved JSON projection through this reducer.
    """
    require(required and not (simulator and model), 'empty or ambiguous platform')
    triple = (r'arm64-apple-macosx?\d+(?:\.\d+){1,2}' if model else
              r'arm64-apple-ios15\.0(?:\.0)?' + ('-simulator' if simulator else ''))
    mode = 'model' if model else 'dbg' if simulator else 'opt'
    audit = {target: {} for target in required}
    actions, objects, runs, depfiles = set(), set(), set(), set()
    for row in rows:
        target = row.get('target')
        require(target in required, ('unexpected target', target))
        files = required[target]
        native = any(p.endswith(('.m', '.c')) for p in files)
        kinds = ('ObjcCompile', 'CppCompile') if native else ('SwiftCompile',)
        sources = row.get('sources', [])
        require(isinstance(sources, list) and sources and len(set(sources)) == len(sources)
                and all(p in files and p.endswith(('.m', '.c') if native else '.swift') for p in sources)
                and (not native or len(sources) == 1), ('ambiguous compiler inputs', target, sources))
        # Preserve the concrete driver choice through extraction and replay.
        # -Ounchecked can discard preconditions, including the rollback guard.
        approved = (('-O', '-O1', '-O2', '-O3', '-Os', '-Oz') if native else
                    (None, '-Onone') if simulator or model else ('-O', '-Osize'))
        require('optimization' in row and row['optimization'] in approved
                and row.get('testing') is (simulator or model), ('unapproved compiler profile', target))
        diagnostics = row.get('diagnostics')
        permitted = ([[], ['DEBUG']] if model else
                     [['JERKGRAM_PERF_AUDIT'], ['DEBUG', 'JERKGRAM_PERF_AUDIT']] if simulator else [[]])
        require(diagnostics in permitted, ('missing or inconsistent diagnostic conditions', target, diagnostics))
        key = row.get('digest')
        require(row.get('mnemonic') in kinds and re.fullmatch('[a-f0-9]{64}', key or '') and key not in actions
                and row.get('mode') == mode and type(row.get('exit')) is int and row['exit'] == 0
                and row.get('status') in ('', 'SUCCESS') and len(row.get('triples', [])) == 1
                and re.fullmatch(triple, row['triples'][0]), ('invalid or duplicate compile', target))
        actions.add(key)
        run_id = row.get('invocation','')
        require(re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',run_id), 'invalid invocation')
        runs.add(run_id)
        require(simulator or len(runs) == 1, 'mixed build invocations')
        bindings, outputs = row.get('bindings', {}), row.get('objects', {})
        require(row.get('identity') in (('bazel','spawn') if simulator or model else ('bazel',))
                and re.fullmatch('[a-f0-9]{64}', row.get('command',''))
                and set(sources) == bindings.keys() and set(bindings.values()) == outputs.keys()
                and objects.isdisjoint(outputs), ('missing or duplicate object binding', target))
        for name, info in outputs.items():
            require(artifacts.relative(name) and name.startswith('bazel-out/') and name.endswith('.o')
                    and re.fullmatch('[a-f0-9]{64}', info.get('sha256','')) and type(info.get('size')) is int
                    and info['size'] > 32 and type(info.get('platform')) is int and info.get('platform') == (1 if model else 7 if simulator else 2)
                    and info.get('minimum') == artifacts.deployment(row['triples'][0]),
                    ('wrong object', name))
        objects.update(outputs)
        headers = HEADER_OWNERS.get(sources[0], sorted(p for p in files if p.endswith('.h')))
        dependency = row.get('dependency')
        if headers or dependency is not None:
            require(native and isinstance(dependency, dict)
                    and dependency.get('source') == sources[0] and dependency.get('object') == bindings[sources[0]]
                    and dependency.get('kind') in ('-MD', '-MMD') and dependency.get('headers') == headers
                    and type(dependency.get('size')) is int and 0 < dependency['size'] <= 16 * 1024**2
                    and isinstance(dependency.get('sha256'), str) and re.fullmatch('[a-f0-9]{64}', dependency['sha256']), ('unproven headers', target))
            name = dependency.get('path')
            require(artifacts.relative(name) and name.startswith('bazel-out/') and name.endswith('.d')
                    and name not in depfiles, ('missing or repeated dependency output', name))
            depfiles.add(name)
            if 'cas' in dependency:
                sha = dependency['sha256']
                require(row.get('cache_hit') is True and row.get('runner')=='disk cache hit'
                        and row['identity']=='bazel' and dependency['cas']==f'seed/cas/{sha[:2]}/{sha}',
                        'unbound cached dependencies')
        supplied = row.get('inputs', {})
        require(supplied and all(re.fullmatch('[a-f0-9]{64}', value) and value == files.get(path)
                                 for path, value in supplied.items()), ('compiler digest mismatch', target))
        for path in sources + headers:
            require(path in supplied and path not in audit[target], ('ambiguous or missing binding', target, path))
            audit[target][path] = key
    for target, files in required.items():
        require(files and audit[target].keys() == files.keys(), ('unproven compiler inputs', target, sorted(files.keys() - audit[target].keys())))
    return audit


def replay_build(result, required, evidence, scratch, *, action_keys=None):
    """JSON summaries alone cannot authorize cache publication or owner checks."""
    run = result['invocation']
    completed, _ = bazel.read(scratch/'events.jsonl',run,list(required),result['exit'])
    require(artifacts.equal(completed, result['completed']), 'changed target completion')
    rows = read_actions(scratch/'execution.zst',required,scratch/'official',run,action_keys=action_keys)
    require(artifacts.equal(rows,result['selected']) and artifacts.equal(rows,artifacts.load(evidence/'actions.json')),
            'changed action evidence')
    return rows


def test_run(source, scratch, evidence, name, run, groups, required):
    """Check the original artifacts before the next filter reuses the same path."""
    completed, outputs = bazel.read(scratch/(name+'.jsonl'),run,list(groups),0,source=source)
    for label, group in groups.items():
        for leaf, expected_digest in outputs[label].items():
            require(artifacts.checksum(evidence/(group+'-'+leaf)) == expected_digest,
                    ('wrong saved test output', label, leaf))
    rows = read_actions(scratch/(name+'.zst'), required, source, run, outputs)
    return rows, dict(invocation=run, completed=completed, outputs=outputs)


def test_receipt(group, log, xml, required, **options):
    swift_suite = None
    if group == MODEL_GROUP and options.get('module') == MODEL_MODULE and options.get('wrapper') == MODEL_WRAPPER:
        require(set(required) == model_methods(), 'incomplete swift_test method registry')
        swift_suite = MODEL_MODULE, MODEL_GROUP
    import native_streams
    return native_streams.receipt(receipts, group, log, xml, required, swift_suite=swift_suite, **options)


MODEL_GROUP = 'MessageTranscriberTests'
ENGINE = resources.ENGINE
MODEL_TARGET = '//' + ENGINE + ':ChatInputDictationEngineTests'
ENGINE_TARGET = '//' + ENGINE + ':ChatInputDictationEngine'
MODEL_WRAPPER = MODEL_TARGET[2:].replace(':','/')
MODEL_MODULE = MODEL_WRAPPER.replace('/','_')
DISCOVERER = driver.SWIFT_TOOLS + 'test_discoverer/test_discoverer'
DISCOVERY_MAIN = 'bazel-out/darwin_arm64-dbg/bin/' + MODEL_WRAPPER + '_test_discovery_srcs/main.swift'


# Keep the existing UI compilation cacheable. Only the two target/action
# tests need UIApplication. They also compile into an independent, very
# small plug-in for the editor host. A hit on one module cannot prove the other.
SWITCH_CLASS = 'ItemListSwitchConfirmationTests'
SWITCH_TARGET = '//Tests/ComposerHarness:SwitchChecks'
SWITCH_LIBRARY = '//AccumulatedTests:SwitchChecksLib'


def simulator_graph(required):
    source = 'AccumulatedTests/' + SWITCH_CLASS + '.swift'
    require(SWITCH_LIBRARY not in required, 'duplicate hosted library')
    return {**required, SWITCH_LIBRARY:{source:required[TEST_LIBS['UI']][source]}}


def simulator_methods():
    groups = methods()
    hosted = {m for m in groups['UI'] if m.startswith(SWITCH_CLASS+'.')}
    require(len(hosted)==2 and len(groups['UI'])==150 and 'Switch' not in groups, 'unexpected UIKit coverage')
    groups['UI'] -= hosted
    groups['Switch'] = hosted
    return groups


def ui_filter():
    return ','.join(sorted({name.split('.')[0] for name in simulator_methods()['UI']}))


def logic_groups():
    names = simulator_methods()['UI']
    audio = {method for method in names if method.startswith('ConversionOwnershipTests.')}
    require(len(audio)==5 and len(names-audio)==139,'unexpected logic test sets')
    return {'UI':names-audio,'UIAudio':audio}


def select_classes(methods):
    return ','.join(sorted({name.split('.')[0] for name in methods}))


def join_logic(receipts, hosted):
    groups = logic_groups()
    require(receipts=={k:sorted(v) for k,v in groups.items()} and hosted.keys()=={'Switch','HarnessAccountContextTests'},
            'incomplete logic or hosted tests')
    return dict(hosted,UI=sorted(receipts['UI']+receipts['UIAudio']))


def merge_ui(receipts):
    groups = simulator_methods()
    require(all(receipts.get(k)==sorted(groups[k]) for k in ('UI','Switch')), 'incomplete or overlapping UI tests')
    result = dict(receipts)
    result['UI'] = sorted(result['UI']+result.pop('Switch'))
    return result


def model_methods(root=HERE):
    cases = (root / 'model-methods.txt').read_text().splitlines()
    require(len(cases) == len(set(cases)) == 24 and all(
        re.fullmatch(r'MessageTranscriberTests\.test\w+', case) for case in cases), 'incomplete model registry')
    return set(cases)


def model_expected(manifest, root=HERE):
    listing = catalog(root)
    require(listing.keys() == manifest['files'].keys(), 'unreviewed model paths')
    inputs = {ENGINE_TARGET: {}, MODEL_TARGET: {}}
    for path, (kind, target) in listing.items():
        if kind == 'model':
            require(target == MODEL_TARGET, ('wrong model test target', target))
            inputs[target][path] = manifest['files'][path]
        elif kind == 'swift' and target == ENGINE_TARGET:
            inputs[target][path] = manifest['files'][path]
    require(all(inputs.values()), 'missing model or engine')
    lock = resources.pinned(manifest)
    require({p:h for files in inputs.values() for p,h in files.items()} == lock['sources'], 'model source drift')
    support = lock['support']
    for name in (resources.PROBE, resources.STORE):
        inputs[MODEL_TARGET][name] = support[name]
    return inputs


def test_module(rows, target):
    modules = {row.get('module') for row in rows if row['target'] == target}
    require(len(modules) == 1 and None not in modules and re.fullmatch(r'\w+', next(iter(modules))),
            ('missing or ambiguous test module', target))
    return modules.pop()


def methods(root=HERE):
    result = defaultdict(set)
    for line in (root / 'methods.tsv').read_text().splitlines():
        group, case = line.split('\t')
        require(case not in result[group] and re.fullmatch(r'\w+\.test\w+', case), case)
        result[group].add(case)
    require(set(result) == (set(TEST_LIBS) - {'Harness', 'SettingsModel'}) | {'HarnessAccountContextTests', 'HarnessExternalSetUndoTests'}, 'missing suite')
    require(all(result.values()), 'empty test group')
    return dict(result)


MODEL_DATA = resources.DATA


def check_model_receipt(evidence, manifest):
    """Offline consistency check. It cannot certify the build without its execroot."""
    return model_receipt_fields(evidence, manifest['head'], resources.pinned(manifest),
                                artifacts.checksum(resources.LOCK), model_expected(manifest))


def model_receipt_fields(evidence, head, lock, digest, expected):
    """Compare one historical or live receipt against its own producer and checked inputs."""
    result = artifacts.load(evidence/'model.json')
    rows = artifacts.load(evidence/'model-actions.json')
    require(result['head'] == head and result['target'] == MODEL_TARGET
            and type(result['exit']) is int and result['exit'] == 0, 'wrong model run')
    require(result['files'] == lock['files'] and result['decoded'] == lock['decoded']
            and result['lock'] == digest, 'model pin mismatch')
    run = result['run']
    require(artifacts.equal(run['completed'],[[MODEL_TARGET,True]])
            and run['outputs'] == {MODEL_TARGET:{leaf:artifacts.checksum(evidence/('model-'+leaf))
                                                  for leaf in ('test.log','test.xml')}}
            and re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',run['invocation'])
            and all(row['invocation'] == run['invocation'] for row in rows), 'mixed model runs')
    require(verify(rows, expected, model=True) == result['audit'], 'wrong model inputs')
    log, xml = evidence/'model-test.log', evidence/'model-test.xml'
    tested = test_receipt(MODEL_GROUP, log, xml, model_methods(),
                          module=test_module(rows, MODEL_TARGET), wrapper=MODEL_TARGET[2:].replace(':', '/'))
    require(tested == result['tested'], 'incomplete model methods')
    require(artifacts.equal(result['reads'],resources.usage(log, xml, run['invocation'], lock)), 'wrong model use')
    return result, rows


def check_model_evidence(evidence, manifest, source=None, scratch=None):
    if __package__:
        from . import model
    else:
        import model
    result, rows = check_model_receipt(evidence, manifest)
    require(source is not None and scratch is not None, 'model run requires materialized build evidence')
    require(model.fixtures(source) == result['files'], 'changed model fixtures')
    raw, run = test_run(source, scratch, evidence, 'model', result['run']['invocation'],
                        {MODEL_TARGET:'model'}, model_expected(manifest))
    require(artifacts.equal(raw,rows) and artifacts.equal(run,result['run']), 'changed model execution')
