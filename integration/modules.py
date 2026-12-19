import os, re, subprocess, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'campaign02'))
from prepare import SOURCE, EVIDENCE, SCRATCH, BAZEL, OFFICIAL, sha, write_json
import proof
manifest = proof.artifacts.load(here/'source.json')
if not __debug__ or manifest['head'] != (here/'source-commit.txt').read_text().strip():
    raise ValueError('unreviewed source revision or disabled assertions')
assert manifest['base']==OFFICIAL and sha(here/'parity.patch')==manifest['patch'] and manifest['layers']=={'source.patch': '77b0532b7aea7fa9ecef5946be9545a09bfb53044fffa6f8ff3aaed4a71e1f42', 'application.patch': '25cb815b42c190931a454de8c55bfd209c9ee1748cbacecc8dd9851691f2c021'}
def git(*args):
    return subprocess.check_output(['git',*args],cwd=SOURCE,text=True).splitlines()
for name in ('source.patch','application.patch','parity.patch'):
    if name != 'parity.patch':
        assert sha(here/name)==manifest['layers'][name]
    git('apply','--index',str(here/name))
assert set(git('diff','--cached','--no-renames','--name-only',OFFICIAL))==set(manifest['files'])
def verify():
    assert all(sha(SOURCE/p)==h for p,h in manifest['files'].items())
verify()
write_json(EVIDENCE/'verified.json',manifest)
conf=SOURCE/'build-input/configuration-repository'
text=(SOURCE/'build-system/example-configuration/variables.bzl').read_text()
for k,v in dict(telegram_bundle_id='org.example.jerkgram.compatibility',telegram_api_id='0',telegram_api_hash='0'*32,telegram_team_id='0'*10).items():
    text,n=re.subn(rf'(?m)^{k}\s*=\s*"[^"\n]*"$',f'{k} = "{v}"',text)
    assert n==1
(conf/'variables.bzl').write_text(text+'\ntelegram_bazel_path = "."\ntelegram_use_xcode_managed_codesigning = False\n')
# Pin the exact source bindings as well as the ordered owner list.
if sha(here.parent/'campaign02/compact.py') != 'cf3b42433a98f1ffa7aaa97a5f153c3b55f2a8a28e9f8c814ec50bc7179fff8c':
    raise ValueError('unreviewed compact decoder')
if sha(here/'inputs.tsv') != '54d590f397a73f1300d8221a898e04d5c1815b6bbdcbd4e6d184926e71afb23f':
    raise ValueError('unreviewed compiler paths')
if sha(here/'support.tsv') != '76032c4026ecc15f5337c522447b67d984078e068ab889e0b865588482778e2f':
    raise ValueError('unreviewed test support')
if sha(here/'methods.tsv') != '217a5fc2adccc6271370695cbb7b0ced2e4e1ce464c26447b58b104d7f75d258':
    raise ValueError('unreviewed methods')
if sha(here/'model-methods.txt') != 'c91a2b99ccf44905bfdaceedc126c802027f7809151e08a71065f173e57bd3d0':
    raise ValueError('unreviewed model methods')
for name, digest in {
    'native_extra.py': 'fe0b83af198a7c093be4354d4e22259845fbcfcefdf68a3562cb68f5c435440a',
    'ui_bundle.py': 'cf416be2c25b800f3cd7bb5837f4e1bdc7f7d136bdea6faf223ed78c1c36b5b2',
    'settings-methods.txt': '22857e71c3365886341de9125b200e9a70e4c223abf6c6e157e2519a0add6e67',
    'retain.py': 'df631c600244c5293b7285da27981035a63f515da5c8e01627534674bd7b3b08',
    'controls.py': '11f08a489579aaab502f736ce568dc56b23a834b9f1f4b4b05e8d7c1aeda9e94',
    'native_carry.py': '03e059855e27566a4b280b08658bfccae5c1bcd5037f1a8d8bf08143d5c8e86f',
    'prerequisite.py': '64244cecfcc303d8117456745c06b810fee667f5cad37f8d42c8c0c3d81f50ea',

    'prior_tests.py': 'c8f41b57d3ca7244bb48b35132412ecec2ef05bdf2f956073b7d848b2ad47151',
    'simulator_device.py': 'fe34142d349894d956ab73acbb1bf5910ec1a3eff5c2e146f7a3f8fd7b50150d',
    'proof.py': 'ffac545e215c06e5d1f02a41b671deb62bf995d8ef4bf78eb6e80fc2f40237a4',
    'driver.py': '6ae9c82f2f0d97acd875f31e7bb2dcbca9355def160cb53e42935152d90023e3',
    'artifacts.py': 'd19f4ccca28b723378db6b1a4978f6a6f4aee8ed5346f692c3360961f646f335',
    'bazel.py': 'f4781e7edbaad076c39283565b014d28335fc24e87f6731125375a889178c09a',
    'receipts.py': 'efd65b149b522ec97ed389fe5483ab594493cfc891f7d06b2ebb859dfeedf5c5',
    'model.py': 'ee3599211ba4d5c764a74f382bafca7b1a484d4302492cba89f68da1c7f32f81',
    'resources.py': '09001feb684ef8ec683d1d9d496e2e96ec351011dd6a01dd457290c739e50e78',
    'model-resources.json': 'ab23ac53ec231e35fa4f728c151700ca1f420a0fb8dc68179f472fb17102eefa',
    'model-probe.swift.inc': 'f4cb5cd4f9e7d64549d3ceef9bda859104b30e95e61e0657dc013f9a9c97c51f',
    'acceptance.py': 'e7906f0fd4960e16a87cf8988f3f90e540ee6483f709a73013e6ecda51095041',
}.items():
    if sha(here/name) != digest:
        raise ValueError('unreviewed evidence validator ' + name)
required = proof.expected(manifest)
targets = manifest['targets']
# Importing the module from Swift need not compile the Objective-C archive.
# Ask for its actual library output in this same production invocation.
native_targets = ['//submodules/BuildConfig:BuildConfig', '//submodules/RMIntro:RMIntro', '//third-party/ZipArchive:ZipArchive']
requested = [*targets, *native_targets]
# The isolated simulator runner needs the same checked patch and dummy
# configuration but no production outputs, AC/CAS restoration or deployment.
if sys.argv[1:] == ['prepare-simulator']:
    sys.exit(0)
assert len(sys.argv) == 1
start=[str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'output')]
flags=['-c','opt','--ios_minimum_os=15.0','--xcode_version=27.1','--cpu=ios_arm64','--ios_multi_cpus=arm64','--platforms=@build_bazel_apple_support//platforms:ios_arm64','--check_direct_dependencies=off','--define=buildNumber=1','--disk_cache='+os.environ['SETTINGS2_RELEASE_CACHE'],'--remote_cache=','--remote_executor=','--jobs=6','--materialize_param_files','--keep_going']
flags.append(proof.bazel.compiler_outputs(required))
log=SCRATCH/'execution.zst'
run=proof.bazel.invocation()
try:
    with (EVIDENCE/'configured.txt').open('w') as f:
        configured=subprocess.run(start+['cquery',*flags,'--output=label','set('+' '.join(requested)+')'],cwd=SOURCE,stdout=f)
    cmd=start+['build',*flags,'--invocation_id='+run,'--execution_log_compact_file='+str(log),'--build_event_json_file='+str(SCRATCH/'events.jsonl'),*requested]
    begin=time.monotonic()
    result=subprocess.run(cmd,cwd=SOURCE)
    elapsed=time.monotonic()-begin
    write_json(EVIDENCE/'production-process.json',dict(invocation=run,exit=result.returncode,graph_exit=configured.returncode,
               seconds=elapsed,targets=requested,flags=flags))
    configured.check_returncode()
    verify()
    rows=[]
    if log.exists():
        rows=proof.read_actions(log, required, SOURCE, run)
    for row in rows:
        dep = row.get('dependency')
        if dep and 'cas' in dep:
            path = EVIDENCE/dep['cas']
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as copy:
                copy.write(proof.artifacts.regular(SCRATCH,dep['cas']).read_bytes())
            proof.require(sha(path)==dep['sha256'], 'changed cached dependency')
    write_json(EVIDENCE/'actions.json', rows)
    completed,_=proof.bazel.read(SCRATCH/'events.jsonl',run,requested,result.returncode)
    summary=dict(seconds=elapsed,exit=result.returncode,targets=targets,flags=flags,
                 selected=rows,completed=completed,invocation=run)
    write_json(EVIDENCE/'modules.json',summary)
    print(summary['completed'],flush=True)
    if result.returncode == 0:
        proof.verify(rows, required)
    assert result.returncode == 0 and len(summary['completed']) == len(requested)
    assert {n for n,ok in summary['completed'] if ok is True} == set(requested)
finally:
    subprocess.run(start+['shutdown'],cwd=SOURCE,check=False)
