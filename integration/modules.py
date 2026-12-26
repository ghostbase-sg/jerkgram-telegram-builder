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
if sha(here/'inputs.tsv') != '7dd3502f87b4e9632ef1f2c49f470a8d679d375d6a5bb73e6398dacc294d904c':
    raise ValueError('unreviewed compiler paths')
if sha(here/'support.tsv') != '76032c4026ecc15f5337c522447b67d984078e068ab889e0b865588482778e2f':
    raise ValueError('unreviewed test support')
if sha(here/'methods.tsv') != '1857dfbc4755dcb10c3a45e636e4d4d4eab62e0a479e2feac6415eb358d673c9':
    raise ValueError('unreviewed methods')
if sha(here/'model-methods.txt') != 'c91a2b99ccf44905bfdaceedc126c802027f7809151e08a71065f173e57bd3d0':
    raise ValueError('unreviewed model methods')
for name, digest in {
    'native_extra.py': '0075506f342c12f9294127a7b306b409dcc1ce137b008010d931f94b95d46e48',
    'native_streams.py': 'ba8a6c1e389c4a061615d85c8a966b59856275b7a155351bbaa4cf2e7e79e37d',
    'ui_bundle.py': 'cf416be2c25b800f3cd7bb5837f4e1bdc7f7d136bdea6faf223ed78c1c36b5b2',
    'settings-methods.txt': '22857e71c3365886341de9125b200e9a70e4c223abf6c6e157e2519a0add6e67',
    'retain.py': 'df631c600244c5293b7285da27981035a63f515da5c8e01627534674bd7b3b08',
    'assets.py': 'f1711ca51aacbbf2b36cd9f4f19aa3b5368b7e1a5af521eb6a1eb082f5804ae8',
    'controls.py': '8574b6be9909883b9739ee188903707a831e69fac63eb3b7a32af27b0d08a42d',

    'prior_tests.py': 'c8f41b57d3ca7244bb48b35132412ecec2ef05bdf2f956073b7d848b2ad47151',
    'simulator_device.py': 'fe34142d349894d956ab73acbb1bf5910ec1a3eff5c2e146f7a3f8fd7b50150d',
    'proof.py': '763319c4e08c09df0badf18656ca0121d5060a002137de74f07f681b62bb4c48',
    'driver.py': '6ae9c82f2f0d97acd875f31e7bb2dcbca9355def160cb53e42935152d90023e3',
    'artifacts.py': 'd19f4ccca28b723378db6b1a4978f6a6f4aee8ed5346f692c3360961f646f335',
    'bazel.py': 'f4781e7edbaad076c39283565b014d28335fc24e87f6731125375a889178c09a',
    'receipts.py': 'efd65b149b522ec97ed389fe5483ab594493cfc891f7d06b2ebb859dfeedf5c5',
    'model.py': '9d1d885252a889126d63b1e3733b31701563fac4cbf25d3d95d05c18a25bbaea',
    'resources.py': '09001feb684ef8ec683d1d9d496e2e96ec351011dd6a01dd457290c739e50e78',
    'model-resources.json': '3a2e9d42743d657e68d329c0508b5a2a1fc7c09f86b70b233e449b8aa57011c0',
    'model-probe.swift.inc': 'f4cb5cd4f9e7d64549d3ceef9bda859104b30e95e61e0657dc013f9a9c97c51f',
    'acceptance.py': '0d4ad6c66f23f197647fa54b08e185f83def58dd9c999d731eeec99c1be122ea',
}.items():
    if sha(here/name) != digest:
        raise ValueError('unreviewed evidence validator ' + name)
required = proof.expected(manifest)
targets = manifest['targets']
# Importing the module from Swift need not compile the Objective-C archive.
# Ask for its actual library output in this same production invocation.
native_targets = ['//submodules/BuildConfig:BuildConfig', '//submodules/LegacyComponents:LegacyComponents', '//submodules/RMIntro:RMIntro', '//third-party/ZipArchive:ZipArchive']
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
