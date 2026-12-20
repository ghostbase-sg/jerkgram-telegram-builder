"""One production action audit and one simulator XCTest group. Never build the app."""
import json, shutil, subprocess, sys
import proof
import native_extra
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'campaign02'))
from prepare import SOURCE, EVIDENCE, SCRATCH, BAZEL, sha, write_json

m=proof.artifacts.load(here/'source.json')
if not __debug__ or m['head'] != (here/'source-commit.txt').read_text().strip():
    raise ValueError('unreviewed source revision or disabled assertions')
assert all(sha(SOURCE/p)==h for p,h in m['files'].items())
if sys.argv[1:] == ['owners']:
    result=proof.artifacts.load(EVIDENCE/'modules.json')
    proof.require(result['exit'] == 0 and result['targets'] == m['targets'], 'failed or incomplete build')
    rows=proof.replay_build(result,proof.expected(m),EVIDENCE,SCRATCH)
    audit=proof.verify(rows, proof.expected(m))
    write_json(EVIDENCE/'owners.json',audit)
    print({t:len(v) for t,v in audit.items()})
    sys.exit()
if sys.argv[1:] == ['settings-model']:
    native_extra.settings_run(proof, m, SOURCE, EVIDENCE, SCRATCH, BAZEL, write_json)
    sys.exit()
if sys.argv[1:] == ['model']:
    import model
    model.run(m, SOURCE, EVIDENCE, SCRATCH, BAZEL, write_json)
    sys.exit()
proof.require(sys.argv[1:] == ['tests'], 'no reuse of stale simulator evidence')

tests=SOURCE/'AccumulatedTests'
tests.mkdir()
inputs={}
groups={'Postbox':[], 'TelegramCore':[], 'UI':[], 'Display':[]}
listing=proof.catalog()
for name,digest in m['files'].items():
    kind, group = listing[name]
    if kind != 'test':
        continue
    base=Path(name).name
    assert base not in inputs and sha(SOURCE/name)==digest
    inputs[base]=digest
    if group not in groups:
        continue
    if group in ('Postbox', 'TelegramCore'):
        groups[group].append('Tests/'+base)
    else:
        groups[group].append(base)
        shutil.copyfile(SOURCE/name,tests/base)
        assert sha(tests/base)==digest
support = proof.support()
for name,digest in support.items():
    fixture=Path(name)
    assert fixture.name not in inputs and sha(SOURCE/fixture)==digest
    if name.startswith('submodules/Postbox/'):
        groups['Postbox'].append('Tests/'+fixture.name)
    elif name.startswith('submodules/Display/'):
        shutil.copyfile(SOURCE/fixture,tests/fixture.name)
        assert sha(tests/fixture.name)==digest
        groups['Display'].append(fixture.name)
write_json(EVIDENCE/'support-files.json', support)
required = proof.expected(m, simulator=True)
assert all(groups.values()) and 'JerkgramDiagnosticSessionTests.swift' in inputs
write_json(EVIDENCE/'xctest-inputs.json',inputs)
runtimes=json.loads(subprocess.check_output(['xcrun','simctl','list','runtimes','-j']))['runtimes']
versions=[r['version'] for r in runtimes if r['isAvailable'] and '.iOS-' in r['identifier']]
print('iOS simulator runtimes:',versions,flush=True)
version='27.1' if '27.1' in versions else max(versions,key=lambda s:tuple(map(int,s.split('.'))))
record=next(r for r in runtimes if r['isAvailable'] and '.iOS-' in r['identifier'] and r['version']==version)
phone=next((v['name'] for v in record.get('supportedDeviceTypes',[]) if v['name'].startswith('iPhone ')), 'iPhone 16')
header='''load("@build_bazel_rules_swift//swift:swift.bzl", "swift_library")
load("@build_bazel_rules_apple//apple:ios.bzl", "ios_unit_test")
load("@build_bazel_rules_apple//apple/testing/default_runner:ios_test_runner.bzl", "ios_test_runner")
ios_test_runner(name="Runner",device_type=%s,os_version="%s")
'''%(json.dumps(phone),version)
deps={
    'Postbox':['Postbox','SSignalKit/SwiftSignalKit'],
    'TelegramCore':['TelegramCore','SettingsUI','Postbox','SSignalKit/SwiftSignalKit','MtProtoKit','TelegramApi'],
    'Display':['Display','AsyncDisplayKit','LegacyMediaPickerUI','TelegramUIPreferences','SSignalKit/SwiftSignalKit','TelegramUI/Components/Chat/ChatInputDictationEngine'],
    'UI':['TextFormat','AsyncDisplayKit','TelegramCallsUI','TelegramUI/Components/PeerInfo/PeerInfoScreen','ItemListUI','Media/ConvertOpusToAAC','TelegramUI/Components/Chat/ChatTextInputPanelNode','TelegramUI/Components/ShareExtensionContext','SettingsUI','AccountContext','Display','TelegramCore','TelegramUIPreferences','TelegramPresentationData','SSignalKit/SwiftSignalKit','TelegramUI/Components/Chat/ChatMessageDateAndStatusNode','TelegramUI/Components/PeerInfo/PeerInfoCommon','TelegramUI/Components/StorageUsageScreen','TelegramUI/Components/TextProcessingScreen'],
}
targets=[]
for group,files in groups.items():
    label=group+'Checks'
    libs=['//submodules/'+dep for dep in deps[group]]
    # Postbox has package-scoped visibility. Keep these tests at their
    # native source locations. No visibility edits or duplicate Swift sources.
    native = group in ('Postbox', 'TelegramCore')
    package = 'submodules/'+group if native else 'AccumulatedTests'
    runner = label+'Runner' if native else 'Runner'
    snippet = ('ios_test_runner(name="%s",device_type=%s,os_version="%s")\n'%(runner,json.dumps(phone),version)) if native else ''
    snippet+='swift_library(name="%sLib",testonly=True,srcs=%r,deps=%r)\n'%(label,files,libs)
    snippet+='ios_unit_test(name="%s",minimum_os_version="15.0",runner=":%s",deps=[":%sLib"],linkopts=["-framework","MediaPlayer"])\n'%(label,runner,label)
    if group == 'UI':
        host = 'test_host="//submodules/Display:WindowTestHost",env={"STARTUP_TIMEOUT_SEC":"480"},'
        snippet = snippet.replace('ios_unit_test(', 'ios_unit_test('+host)
    if native:
        overlay=SOURCE/package/'BUILD.bazel'
        assert not overlay.exists()
        overlay.write_text((SOURCE/package/'BUILD').read_text()+'\n'+snippet)
    else:
        header+=snippet
    targets.append('//'+package+':'+label)
# Do not link the whole settings/media graph into the hosted plug-in.
# ComposerHarness already links ItemListUI. Keep the two consumers of the
# one reviewed file explicit in both the build and the object verifier.
header += ('swift_library(name="SwitchChecksLib",testonly=True,srcs=["%s.swift"],'
           'deps=["//submodules/ItemListUI"],visibility=["//Tests/ComposerHarness:__pkg__"])\n') % proof.SWITCH_CLASS
(tests/'BUILD').write_text(header)
# Use existing test libraries in their own packages. Hosted editor tests
# require the real app resources. No shared or user simulator is selected.
for group in ('Widget', 'Speech', 'Harness'):
    package, library = proof.TEST_LIBS[group][2:].split(':')
    overlay = SOURCE/package/'BUILD.bazel'
    assert not overlay.exists()
    # The pinned rules_apple runner uses STARTUP_TIMEOUT_SEC when writing
    # xctestrunner's launch_options.json. Its 150 s default rebooted a booted
    # simulator before the first case in both apps. Keep Bazel's 600 s cap
    # and reserve the last two minutes for the actual suite and teardown.
    startup = ', env={"STARTUP_TIMEOUT_SEC":"480"}'
    extra = (', test_host=":ComposerHarness", linkopts=["-framework", "MediaPlayer"]'+startup
             if group == 'Harness' else '')
    label = group + 'Checks'
    content = (SOURCE/package/'BUILD').read_text() + (
        '\nios_test_runner(name="%sRunner",device_type=%s,os_version="%s")\n'
        'ios_unit_test(name="%s",minimum_os_version="15.0",runner=":%sRunner",deps=[":%s"]%s)\n'
    ) % (label, json.dumps(phone), version, label, label, library, extra)
    if group=='Harness':
        content += ('ios_unit_test(name="SwitchChecks",minimum_os_version="15.0",runner=":HarnessChecksRunner",'
                    'deps=["%s"]%s)\n') % (proof.SWITCH_LIBRARY,extra)
    overlay.write_text(content)
    targets.append('//' + package + ':' + label)
targets.append(proof.SWITCH_TARGET)
extra = native_extra.overlays(SOURCE, proof.TEST_LIBS, phone, version)
targets.extend(extra.values())
start=[str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'output')]
# Keep completed XCTest output in the job log even if another test
# bundle is still compiling when the independent runner times out.
flags=['-c','dbg','--ios_minimum_os=15.0','--xcode_version=27.1','--ios_multi_cpus=sim_arm64','--check_direct_dependencies=off','--define=buildNumber=1','--remote_cache=','--remote_executor=','--repository_cache=','--jobs=4',
       '--define=apple.experimental.tree_artifact_outputs=1','--copt=-gline-tables-only',
       '--@build_bazel_rules_swift//swift:copt=-gline-tables-only',
       '--@build_bazel_rules_swift//swift:copt=-j2','--@build_bazel_rules_swift//swift:copt=-DJERKGRAM_PERF_AUDIT','--@build_bazel_rules_swift//swift:copt=-enable-testing','--test_output=all','--test_timeout=600','--materialize_param_files','--keep_going']
# Both debug objects have the same source stem under distinct output
# directories. Preserve the exact materialization selector used in the seed.
flags.append(proof.bazel.compiler_outputs(required))
required=proof.simulator_graph(required)
# Do not share production output bases, disk-cache bytes or uploaded bundles.
# Record available space on the actual volume used by Bazel before checkout tests.
space={'before_graph':shutil.disk_usage(SCRATCH).free}
write_json(EVIDENCE/'simulator-space.json',space)
# Diagnose the whole graph, including independent suites on a visibility error.
config=subprocess.run(start+['cquery',*flags[:flags.index('--test_output=all')],'--keep_going','--output=label','set('+' '.join(targets)+')'],cwd=SOURCE)
space['graph_exit']=config.returncode
if config.returncode == 0:
    import os
    from prepare import OFFICIAL
    proof.require(m['base'] == OFFICIAL, 'wrong simulator source')
    space['checkout_metadata'] = native_extra.release_checkout_metadata(os.environ, SOURCE, OFFICIAL)
space['before_tests']=shutil.disk_usage(SCRATCH).free
write_json(EVIDENCE/'simulator-space.json',space)
restored = EVIDENCE/'restored-simulator.json'
if restored.exists():
    # The validated cache already occupies part of the 32 GiB cold-build budget.
    # Do not credit compressed bytes, temporary bundles or production outputs.
    from checkpoint import simulator_credit
    space['verified_cache_bytes'] = simulator_credit(proof.artifacts.load(restored))
    write_json(EVIDENCE/'simulator-space.json',space)
if not native_extra.simulator_capacity(space['before_tests'], space.get('verified_cache_bytes',0)):
    raise RuntimeError('Insufficient simulator scratch after configuration')
# Confined to this job. Test results are never reused.
# Keep the same output base for all filters. Never reuse a test result.
prior = None
if sys.argv[2:]:
    import prior_tests
    prior = prior_tests.verify(EVIDENCE,SOURCE,m,flags,targets,version)
    write_json(EVIDENCE/'prior-simulator.json',prior)
    hosted = prior_tests.hosted(EVIDENCE,SOURCE,m,flags,targets,version)
    write_json(EVIDENCE/'prior-hosted.json',hosted)
    print('Revalidated independent simulator methods',sum(map(len,prior['methods'].values()))
          +sum(map(len,hosted['methods'].values())),flush=True)
    prior = dict(prior,hosted=hosted['methods'])
flags.append('--disk_cache='+str(SCRATCH/'simulator-cache'))
# Select a dedicated simulator through the pinned rules_apple runner.
# A failed boot must be visible separately from a failed XCTest assertion.
def run_simulator(prior=None):
    from simulator_device import create_device, observe
    runtime=next(r['identifier'] for r in runtimes if r['isAvailable'] and '.iOS-' in r['identifier'] and r['version']==version)
    ctl=['xcrun','simctl']
    model,device=create_device(runtime)
    try:
        status=dict(runtime=runtime,model=model,device=device,booted=False)
        write_json(EVIDENCE/'device.json',status)
        subprocess.run(ctl+['bootstatus',device,'-b'],check=True,timeout=180)
        status['booted']=True
        write_json(EVIDENCE/'device.json',status)
        flags.extend(['--local_test_jobs=1','--nocache_test_results','--test_arg=--destination=platform=ios_simulator,id='+device])
        # Class filters are separate invocations. Copy each receipt before
        # Bazel can reuse the same testlogs path for the next filter.
        rows, failures = [], []
        receipts, runs = {}, {}
        methods = native_extra.partitions(proof.simulator_methods())
        if prior:
            methods.update(proof.logic_groups())
        live = ({k:v for k,v in required.items() if k==proof.TEST_LIBS['UI']}
                if prior else required)
        def execute(batch, name, test_filter=None):
            log = SCRATCH/(name+'.zst')
            run = proof.bazel.invocation()
            args = ['--execution_log_compact_file='+str(log), *proof.bazel.flags(run,SCRATCH/(name+'.jsonl'))]
            if test_filter:
                args.append('--test_filter='+test_filter)
            def snapshot(target, leaf):
                path = SOURCE/'bazel-testlogs'/target[2:].replace(':','/')/leaf
                if path.is_file():
                    stat = path.stat()
                    return (stat.st_ino, stat.st_mtime_ns, stat.st_size)
            previous = {(t,leaf):snapshot(t,leaf) for t in batch for leaf in ('test.log','test.xml')}
            import time
            began = time.time()
            with observe(EVIDENCE/(name+'-host.ndjson')):
                r = subprocess.run(start+['test',*flags,*args,*batch],cwd=SOURCE)
            write_json(EVIDENCE/(name+'-process.json'),dict(invocation=run, targets=batch, filter=test_filter,
                       exit=r.returncode, free=shutil.disk_usage(SCRATCH).free))
            for target in batch:
                folder = SOURCE/'bazel-testlogs'/target[2:].replace(':','/')
                group = name if test_filter else folder.name.removesuffix('Checks')
                for leaf in ('test.log', 'test.xml'):
                    if (folder/leaf).is_file() and snapshot(target,leaf) != previous[target,leaf]:
                        shutil.copyfile(folder/leaf,EVIDENCE/(group+'-'+leaf))
                    elif r.returncode == 0:
                        raise ValueError(('successful process without a test receipt', group, leaf))
            if r.returncode:
                from simulator_device import crash_evidence
                write_json(EVIDENCE/(name+'-diagnosis.json'),crash_evidence(device,began,SOURCE,batch))
                return r
            selected = {t:name if test_filter else t.split(':')[-1].removesuffix('Checks') for t in batch}
            actions, runs[name] = proof.test_run(SOURCE,SCRATCH,EVIDENCE,name,run,selected,live)
            rows.extend(actions)
            # Save each independent invocation before inspecting auxiliary
            # evidence or starting another filter on the same target.
            write_json(EVIDENCE/(name+'-proof.json'),dict(actions=actions,run=runs[name]))
            for target in batch:
                group = name if test_filter else target.split(':')[-1].removesuffix('Checks')
                library = (proof.SWITCH_LIBRARY if group=='Switch' else
                           proof.TEST_LIBS['Harness' if group.startswith('Harness') else 'UI' if group=='UIWindows' else group])
                report = None
                if group in ('Switch','HarnessAccountContextTests','HarnessExternalSetUndoTests','HostedKeyboard',*native_extra.HOSTED_UI):
                    folder = SOURCE/'bazel-testlogs'/target[2:].replace(':','/')
                    report = proof.receipts.read_hosted(folder, EVIDENCE, group, methods[group])
                receipts[group] = proof.test_receipt(group, EVIDENCE/(group+'-test.log'),
                    EVIDENCE/(group+'-test.xml'), methods[group], module=proof.test_module(rows, library),
                    wrapper=target[2:].replace(':', '/'), report=report)
            return r
        def attempt(batch, name, cls=None):
            available = shutil.disk_usage(SCRATCH).free
            space.setdefault('before_batch', {})[name] = available
            write_json(EVIDENCE/'simulator-space.json', space)
            print('Simulator scratch before', name, available, flush=True)
            if available < 3 * 1024**3:
                raise RuntimeError('Insufficient simulator working space before '+name)
            # Keep the first failure and attempt independent filters. Never
            # authorize a partial registry even if the last command passes.
            try:
                result = execute(batch, name, cls)
                if result.returncode:
                    failures.append(result)
            except Exception as exc:
                print('Unconfirmed XCTest evidence', name, repr(exc), flush=True)
                failures.append(exc)
            write_json(EVIDENCE/'suite-errors.json',[str(v) for v in failures])
            if (EVIDENCE/(name+'-process.json')).is_file():
                before = shutil.disk_usage(SCRATCH).free
                count = native_extra.release_test_executables(SCRATCH, batch, name)
                after = shutil.disk_usage(SCRATCH).free
                space.setdefault('retired', {})[name] = dict(files=count, before=before, after=after)
                write_json(EVIDENCE/'simulator-space.json', space)
                print('Simulator test products retired', name, count, before, after, flush=True)
        if prior:
            # One compiled library, two independent test processes. Capture
            # the non-audio results even if the decoder process exits early.
            for group, cases in proof.logic_groups().items():
                attempt([targets[2]],group,proof.select_classes(cases))
        else:
            attempt([targets[n] for n in (0,1,3)], 'simulator')
            for group in ('UI','UIWindows'):
                attempt([targets[2]],group,proof.select_classes(methods[group]))
            for group, target in [('Widget', targets[4]), ('Speech', targets[5])]:
                (cls,) = {case.split('.')[0] for case in methods[group]}
                attempt([target], group, cls)
            attempt([targets[6]],'HarnessAccountContextTests','HarnessAccountContextTests')
            attempt([targets[6]],'HarnessExternalSetUndoTests','HarnessExternalSetUndoTests')
            attempt([targets[7]], 'Switch')
            for group,target in extra.items():
                attempt([target],group,proof.select_classes(methods[group]))
        if failures:
            if isinstance(failures[0], Exception):
                raise failures[0]
            return failures[0]
        else:
            if prior:
                write_json(EVIDENCE/'retry-methods.json',receipts)
                receipts = proof.join_logic(receipts,prior['hosted'])
            import ui_bundle
            compiler, = [r for r in rows if r['target']==proof.TEST_LIBS['UI']]
            linked = ui_bundle.replay(SCRATCH/'UI.zst', runs['UI']['invocation'], compiler=compiler)
            repeated = ui_bundle.replay(SCRATCH/'UIWindows.zst', runs['UIWindows']['invocation'])
            proof.require(linked == repeated, 'window tests used another UIChecks.xctest')
            write_json(EVIDENCE/'ui-bundle.json',dict(tree=linked))
            receipts = proof.merge_ui(native_extra.join_windows(receipts,methods))
            if prior:
                receipts = prior_tests.combine(proof.methods(),prior['methods'],receipts)
            assert receipts == {g:sorted(names) for g,names in proof.methods().items()}
            prefix = 'retry-' if prior else 'simulator-'
            write_json(EVIDENCE/(prefix+'actions.json'), rows)
            write_json(EVIDENCE/(prefix+'inputs.json'), proof.verify(rows, live, simulator=True))
            write_json(EVIDENCE/(prefix+'runs.json'), runs)
            write_json(EVIDENCE/'methods.json', receipts)
        return subprocess.CompletedProcess(targets, 0)
    finally:
        for action in ('shutdown','delete'):
            try:
                subprocess.run(ctl+[action,device],check=False,timeout=60)
            except subprocess.TimeoutExpired:
                print('Simulator cleanup timed out:',action,device,flush=True)

r=run_simulator() if prior is None else run_simulator(prior)
space['after_tests']=shutil.disk_usage(SCRATCH).free
write_json(EVIDENCE/'simulator-space.json',space)
assert all(sha(SOURCE/p)==h for p,h in m['files'].items())
write_json(EVIDENCE/'simulator.json',dict(exit=r.returncode,flags=flags,runtime=version,targets=targets,groups=groups))
r.check_returncode()
config.check_returncode()
# A missing or contradictory macOS receipt still fails the combined gate.
if (EVIDENCE/'prior-model.json').is_file():
    import prior_model
    prior_model.recheck(EVIDENCE, m, SOURCE)
else:
    proof.check_model_evidence(EVIDENCE, m, SOURCE, SCRATCH)
