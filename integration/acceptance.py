"""One production action audit and one simulator XCTest group. Never build the app."""
import json, shutil, subprocess, sys
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'campaign02'))
from prepare import SOURCE, EVIDENCE, SCRATCH, BAZEL, sha, write_json

m=json.loads((here/'source.json').read_text())
assert m['head']=='70ac6d2724f790fd92c87f0c9d52e52b6ed07bb4'
assert all(sha(SOURCE/p)==h for p,h in m['files'].items())
if sys.argv[1]=='owners':
    rows=json.loads((EVIDENCE/'actions.json').read_text())
    owners=(here/'owners.txt').read_text().splitlines()
    audit={t:[a for a in rows if a['target'].lstrip('@')==t and a['mnemonic']=='SwiftCompile' and a['digest']] for t in owners}
    # Capture both proofs, including when either owner is missing.
    zip_actions=[a for a in rows if a['target'].lstrip('@')=='//third-party/ZipArchive:ZipArchive' and a['mnemonic'] in ('ObjcCompile','CppCompile') and a['digest']]
    write_json(EVIDENCE/'zip-actions.json',zip_actions)
    write_json(EVIDENCE/'owners.json',audit)
    print({t:len(v) for t,v in audit.items()})
    assert len(owners)==30 and all(audit.values())
    assert zip_actions, 'no compiled ZipArchive action'
    sys.exit()

tests=SOURCE/'AccumulatedTests'
tests.mkdir()
inputs={}
groups={'Postbox':[], 'TelegramCore':[], 'UI':[], 'Display':[]}
for name,digest in m['files'].items():
    if 'Tests/' not in name or not name.endswith('.swift'):
        continue
    base=Path(name).name
    assert base not in inputs
    inputs[base]=digest
    if name.startswith('Telegram/WidgetKitWidgetTests/'):
        continue
    if name.startswith(('submodules/Postbox/', 'submodules/TelegramCore/')):
        _,package,relative=name.split('/',2)
        assert relative.startswith('Tests/') and sha(SOURCE/name)==digest
        groups[package].append(relative)
        continue
    group = 'Display' if name.startswith(('submodules/Display/','submodules/LegacyMediaPickerUI/','submodules/TelegramUIPreferences/','submodules/TelegramUI/Components/Chat/ChatInputDictationEngine/')) else 'UI'
    groups[group].append(base)
    shutil.copyfile(SOURCE/name,tests/base)
    assert sha(tests/base)==digest
# The unmodified native clock belongs to the same test module as the
# navigation tests. It is support code, not an additional XCTest input.
fixture=Path('submodules/Display/Tests/ManualAnimationTime.swift')
fixture_sha='00d7afa63f355115c7a76ec7916cd4b25c49c16a4c84f5585b6ab84ca4f030f7'
assert fixture.name not in inputs and sha(SOURCE/fixture)==fixture_sha
shutil.copyfile(SOURCE/fixture,tests/fixture.name)
assert sha(tests/fixture.name)==fixture_sha
groups['Display'].append(fixture.name)
write_json(EVIDENCE/'support-files.json',{str(fixture):fixture_sha})
assert len(inputs)==35 and all(groups.values()) and 'JerkgramDiagnosticSessionTests.swift' in inputs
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
    'TelegramCore':['TelegramCore','Postbox','SSignalKit/SwiftSignalKit'],
    'Display':['Display','AsyncDisplayKit','LegacyMediaPickerUI','TelegramUIPreferences','SSignalKit/SwiftSignalKit','TelegramUI/Components/Chat/ChatInputDictationEngine'],
    'UI':['ItemListUI','Media/ConvertOpusToAAC','TelegramUI/Components/Chat/ChatTextInputPanelNode','TelegramUI/Components/ShareExtensionContext','SettingsUI','AccountContext','Display','TelegramCore','TelegramUIPreferences','TelegramPresentationData','SSignalKit/SwiftSignalKit','TelegramUI/Components/Chat/ChatMessageDateAndStatusNode','TelegramUI/Components/PeerInfo/PeerInfoCommon','TelegramUI/Components/StorageUsageScreen','TelegramUI/Components/TextProcessingScreen'],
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
    if native:
        overlay=SOURCE/package/'BUILD.bazel'
        assert not overlay.exists()
        overlay.write_text((SOURCE/package/'BUILD').read_text()+'\n'+snippet)
    else:
        header+=snippet
    targets.append('//'+package+':'+label)
(tests/'BUILD').write_text(header)
# Use the native widget test library in its own package, selecting the
# installed runtime only in this temporary test overlay after production.
widget=SOURCE/'Telegram/BUILD.bazel'
assert not widget.exists()
widget.write_text((SOURCE/'Telegram/BUILD').read_text()+'''
ios_test_runner(name="WidgetChecksRunner",device_type=%s,os_version="%s")
ios_unit_test(name="WidgetChecks",minimum_os_version=minimum_os_version,runner=":WidgetChecksRunner",deps=[":WidgetExtensionTestsLib"])
'''%(json.dumps(phone),version))
targets.append('//Telegram:WidgetChecks')
start=[str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'output')]
flags=['-c','dbg','--ios_minimum_os=15.0','--xcode_version=27.1','--ios_multi_cpus=sim_arm64','--check_direct_dependencies=off','--define=buildNumber=1','--remote_cache=','--remote_executor=','--jobs=6','--@build_bazel_rules_swift//swift:copt=-DJERKGRAM_PERF_AUDIT','--@build_bazel_rules_swift//swift:copt=-enable-testing','--test_output=errors','--test_timeout=600','--keep_going']
# Do not share production output bases, disk-cache bytes or uploaded bundles.
# Record available space on the actual volume used by Bazel before checkout tests.
space={'before_graph':shutil.disk_usage(SCRATCH).free}
write_json(EVIDENCE/'simulator-space.json',space)
# Reject invalid graph/visibility before any simulator compilation.
subprocess.run(start+['cquery',*flags[:flags.index('--test_output=errors')],'--output=label','set('+' '.join(targets)+')'],cwd=SOURCE,check=True)
space['before_tests']=shutil.disk_usage(SCRATCH).free
write_json(EVIDENCE/'simulator-space.json',space)
if space['before_tests'] < 32 * 1024**3:
    raise RuntimeError('Simulator requires a fresh runner with at least 32 GiB available after configuration')
# Select a dedicated simulator through the pinned rules_apple runner.
# A failed boot must be visible separately from a failed XCTest assertion.
def run_simulator():
    from simulator_device import create_device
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
        return subprocess.run(start+['test',*flags,*targets],cwd=SOURCE)
    finally:
        for action in ('shutdown','delete'):
            try:
                subprocess.run(ctl+[action,device],check=False,timeout=60)
            except subprocess.TimeoutExpired:
                print('Simulator cleanup timed out:',action,device,flush=True)

r=run_simulator()
space['after_tests']=shutil.disk_usage(SCRATCH).free
write_json(EVIDENCE/'simulator-space.json',space)
for target in targets:
    folder=SOURCE/'bazel-testlogs'/target[2:].replace(':','/')
    for f in folder.glob('test.*'):
        if f.name in ['test.log','test.xml']: shutil.copyfile(f,EVIDENCE/(folder.name+'-'+f.name))
assert all(sha(SOURCE/p)==h for p,h in m['files'].items())
write_json(EVIDENCE/'simulator.json',dict(exit=r.returncode,flags=flags,runtime=version,targets=targets,groups=groups))
sys.exit(r.returncode)
