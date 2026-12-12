"""One production action audit and one simulator XCTest group. Never build the app."""
import json, shutil, subprocess, sys
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'campaign02'))
from prepare import SOURCE, EVIDENCE, SCRATCH, BAZEL, sha, write_json

m=json.loads((here/'source.json').read_text())
assert m['head']=='ce62239b1d9b1e3e8229c52339210991a94baf2a'
assert all(sha(SOURCE/p)==h for p,h in m['files'].items())
if sys.argv[1]=='owners':
    rows=json.loads((EVIDENCE/'actions.json').read_text())
    owners=(here/'owners.txt').read_text().splitlines()
    audit={t:[a for a in rows if a['target'].lstrip('@')==t and a['mnemonic']=='SwiftCompile' and a['digest']] for t in owners}
    write_json(EVIDENCE/'owners.json',audit)
    print({t:len(v) for t,v in audit.items()})
    assert len(owners)==14 and all(audit.values())
    sys.exit()

tests=SOURCE/'FR09Tests'
tests.mkdir()
for name in m['files']:
    if '/Tests/' in name and name.endswith('.swift'):
        dst=tests/Path(name).name
        assert not dst.exists()
        shutil.copyfile(SOURCE/name,dst)
        if dst.name=='JerkgramSettingsStringsTests.swift':
            # FR08 changed the English title to Build203 About. Correct only this fixture.
            s=dst.read_text()
            assert s.count('"About Jerkgram"')==1
            dst.write_text(s.replace('"About Jerkgram"','"About"'))
write_json(EVIDENCE/'xctest-inputs.json',{p.name:sha(p) for p in tests.glob('*.swift')})
runtimes=json.loads(subprocess.check_output(['xcrun','simctl','list','runtimes','-j']))['runtimes']
versions=[r['version'] for r in runtimes if r['isAvailable'] and '.iOS-' in r['identifier']]
print('iOS simulator runtimes:',versions,flush=True)
version='26.5' if '26.5' in versions else max(versions,default='26.5',key=lambda s:tuple(map(int,s.split('.'))))
(tests/'BUILD').write_text('''load("@build_bazel_rules_swift//swift:swift.bzl", "swift_library")
load("@build_bazel_rules_apple//apple:ios.bzl", "ios_unit_test")
load("@build_bazel_rules_apple//apple/testing/default_runner:ios_test_runner.bzl", "ios_test_runner")
swift_library(
    name = "FR09TestsLib",
    testonly = True,
    srcs = glob(["*.swift"]),
    deps = [
        "//submodules/Display",
        "//submodules/AsyncDisplayKit",
        "//submodules/LegacyMediaPickerUI",
        "//submodules/SettingsUI",
        "//submodules/TelegramCore",
        "//submodules/TelegramUIPreferences",
        "//submodules/TelegramPresentationData",
        "//submodules/SSignalKit/SwiftSignalKit",
        "//submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode",
        "//submodules/TelegramUI/Components/PeerInfo/PeerInfoCommon",
        "//submodules/TelegramUI/Components/StorageUsageScreen",
        "//submodules/TelegramUI/Components/TextProcessingScreen",
    ],
)
ios_test_runner(name="Runner",device_type="iPhone 17",os_version="%s")
ios_unit_test(name="FR09Tests",minimum_os_version="15.0",runner=":Runner",deps=[":FR09TestsLib"],linkopts=["-framework","MediaPlayer"])
'''%version)
start=[str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'output')]
flags=['-c','dbg','--ios_minimum_os=15.0','--xcode_version=27.1','--ios_multi_cpus=sim_arm64','--check_direct_dependencies=off','--define=buildNumber=1','--remote_cache=','--remote_executor=','--jobs=6','--@build_bazel_rules_swift//swift:copt=-DJERKGRAM_PERF_AUDIT','--@build_bazel_rules_swift//swift:copt=-enable-testing','--test_output=errors','--test_timeout=600','--keep_going']
r=subprocess.run(start+['test',*flags,'//FR09Tests:FR09Tests'],cwd=SOURCE)
for f in (SOURCE/'bazel-testlogs/FR09Tests/FR09Tests').glob('test.*'):
    if f.name in ['test.log','test.xml']: shutil.copyfile(f,EVIDENCE/f.name)
write_json(EVIDENCE/'simulator.json',dict(exit=r.returncode,flags=flags,runtime=version))
sys.exit(r.returncode)
