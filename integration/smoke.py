"""Standalone hostless XCTest. No dependency on client modules or production outputs."""
import json, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'campaign02'))
from prepare import SOURCE, EVIDENCE, SCRATCH, BAZEL, write_json

from simulator_device import create_device

ctl=['xcrun','simctl']
runtime='com.apple.CoreSimulator.SimRuntime.iOS-27-1'
model,device=create_device(runtime)
import atexit
atexit.register(subprocess.run,ctl+['delete',device],check=False,timeout=60)
atexit.register(subprocess.run,ctl+['shutdown',device],check=False,timeout=60)
subprocess.run(ctl+['bootstatus',device,'-b'],check=True,timeout=180)
package=SOURCE/'RunnerProbe'
package.mkdir()
(package/'BUILD').write_text('''load("@build_bazel_rules_swift//swift:swift.bzl", "swift_library")
load("@build_bazel_rules_apple//apple:ios.bzl", "ios_unit_test")
load("@build_bazel_rules_apple//apple/testing/default_runner:ios_test_runner.bzl", "ios_test_runner")
ios_test_runner(name="Runner", device_type=%s, os_version="27.1")
swift_library(name="ProbeLib", testonly=True, srcs=["RunnerProbe.swift"])
ios_unit_test(name="Probe", minimum_os_version="15.0", runner=":Runner", deps=[":ProbeLib"])
'''%json.dumps(model))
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
result={'model':model,'runtime':runtime}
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

attempt('explicit_booted','--test_arg=--destination=platform=ios_simulator,id='+device)
assert result['explicit_booted']['passed']
