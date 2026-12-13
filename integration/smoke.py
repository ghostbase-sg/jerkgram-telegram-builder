"""Standalone hostless XCTest. No dependency on client modules or production outputs."""
import json, shutil, subprocess, sys, uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'campaign02'))
from prepare import SOURCE, EVIDENCE, SCRATCH, BAZEL, write_json

# Keep the same command and return code, exposing only the simctl create diagnostic
# that the pinned runner normally discards when returning SIM_ERROR.
patch = SOURCE/'build-system/bazel-patches/simulator-error.patch'
patch.write_text("""--- a/xctestrunner/simulator_control/simulator_util.py
+++ b/xctestrunner/simulator_control/simulator_util.py
@@ -721,5 +721,7 @@
       if (i < (_SIMCTL_MAX_ATTEMPTS - 1) and
           ios_constants.CORESIMULATOR_INTERRUPTED_ERROR in all_output):
         continue
+      if 'create' in command:
+        print('simctl create:', command, process.returncode, all_output, flush=True)
       raise ios_errors.SimError(output)
     return output
""")
module=SOURCE/'MODULE.bazel'
marker='"//build-system/bazel-patches:xctestrunner-expected-failures.patch",'
assert module.read_text().count(marker)==1
module.write_text(module.read_text().replace(marker,marker+'\n        "//build-system/bazel-patches:simulator-error.patch",'))
package=SOURCE/'RunnerProbe'
package.mkdir()
(package/'BUILD').write_text('''load("@build_bazel_rules_swift//swift:swift.bzl", "swift_library")
load("@build_bazel_rules_apple//apple:ios.bzl", "ios_unit_test")
load("@build_bazel_rules_apple//apple/testing/default_runner:ios_test_runner.bzl", "ios_test_runner")
ios_test_runner(name="Runner", device_type="iPhone 17", os_version="27.1")
swift_library(name="ProbeLib", testonly=True, srcs=["RunnerProbe.swift"])
ios_unit_test(name="Probe", minimum_os_version="15.0", runner=":Runner", deps=[":ProbeLib"])
''')
(package/'RunnerProbe.swift').write_text('''import XCTest
import Foundation
final class RunnerProbe: XCTestCase {
    func testSimulatorRuntime() {
        #if targetEnvironment(simulator) && os(iOS)
        XCTAssertTrue(ProcessInfo.processInfo.isOperatingSystemAtLeast(.init(majorVersion: 27, minorVersion: 1, patchVersion: 0)))
        #else
        XCTFail("Requires iOS simulator")
        #endif
    }
}
''')
command=[str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'probe-output'),
         'test','-c','dbg','--ios_minimum_os=15.0','--xcode_version=27.1','--ios_multi_cpus=sim_arm64',
         '--define=buildNumber=1','--remote_cache=','--remote_executor=','--jobs=4','--nocache_test_results',
         '--test_output=all','--test_timeout=180','//RunnerProbe:Probe']
result={}
def attempt(name,*args):
    log=SOURCE/'bazel-testlogs/RunnerProbe/Probe/test.log'
    r=subprocess.run(command+list(args),cwd=SOURCE)
    result[name]=dict(exit=r.returncode,passed=False)
    if log.exists():
        shutil.copyfile(log,EVIDENCE/(name+'.log'))
        lines=log.read_text(errors='replace').splitlines()
        result[name]['passed']=r.returncode==0 and any("testSimulatorRuntime]' passed" in line for line in lines)
    print(name,result[name],flush=True)
    write_json(EVIDENCE/'probe.json',result)

ctl=['xcrun','simctl']
def devices(kind):
    return json.loads(subprocess.check_output(ctl+['list',kind,'-j']))[kind]
runtime,=[r['identifier'] for r in devices('runtimes') if r['isAvailable'] and '.iOS-' in r['identifier'] and r['version']=='27.1']
model,=[d['identifier'] for d in devices('devicetypes') if d['name']=='iPhone 17']
print('Installed identifiers:',runtime,model,flush=True)
attempt('runner')
device=str(uuid.UUID(subprocess.check_output(ctl+['create','Probe-'+uuid.uuid4().hex,model,runtime],text=True).strip())).upper()
try:
    destination='--test_arg=--destination=platform=ios_simulator,id='+device
    attempt('explicit_cold',destination)
    subprocess.run(ctl+['bootstatus',device,'-b'],check=True,timeout=180)
    attempt('explicit_booted',destination)
finally:
    subprocess.run(ctl+['shutdown',device],check=False)
    subprocess.run(ctl+['delete',device],check=False)
assert result['explicit_booted']['passed']
