"""Package an already-verified arm64 application for owner signing. No build or distribution."""
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tarfile
import zipfile

if __package__:
    from . import device_audit as audit, device_build as build, device_replay, proof
else:
    import device_audit as audit
    import device_build as build
    import device_replay
    import proof

require, checksum, HOST, HERE, API_KEY = build.require, build.checksum, build.HOST, build.HERE, build.API_KEY

REPO = 'ghostbase-sg/jerkgram-telegram-builder'
BRANCH = 'infra/jg2-foundation-native'
WORKFLOW = '.github/workflows/jg2-modules.yml'
SCRIPTS = {
    'jerkgram_finalize_build126_keychain_package1.py':'16a46d04689e33e5184ddfb424bc9999ce8c366a4f5c0daa88a8171c09b7deca',
}
PIN = HERE/'device-208.json'

def task():
    require(__debug__ and os.environ['GITHUB_REPOSITORY']==REPO and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH
            and os.environ['GITHUB_RUN_ATTEMPT']=='1' and build.NUMBER=='208','unexpected packaging route')
    pin = proof.artifacts.load(PIN)
    source = proof.artifacts.load(HERE/'source.json')
    require(pin['candidate']==source['head']=='183b8a8e75552d75aa72db8ced49554471fae59f' and pin['source_tree']==source['tree']=='7c2eb3577559a2c72c9f765de0205e8aac52618b'
            and pin['patch']==source['patch'] and pin['builder']=='6f20fa90ac5d2b2761e6ef900f2c399b4df4cc48'
            and pin['build_tool']==checksum(HERE/'device_build.py')=='f8b692c725125b74a95d527f95b149a2cf9aa46aa07f78eb143cb7b5d0fd12ba'
            and (pin['run'],pin['job'],pin['attempt'])==(50556289029,155996315828,1),'different application')
    return pin


def verified_inspection(pin,run,job,item,evidence):
    origin = item['workflow_run']
    require(run['workflow_id']==451043135 and run['event']=='push' and run['path']==WORKFLOW
            and run['repository']['full_name']==run['head_repository']['full_name']==REPO
            and origin['repository_id']==origin['head_repository_id']==1237883391
            and run['id']==job['run_id']==origin['id']==pin['run']
            and job['name']=='controls' and job['id']==pin['job'] and job['conclusion']=='success'
            and run['status']==job['status']=='completed' and run['run_attempt']==job['run_attempt']==1
            and run['head_branch']==job['head_branch']==origin['head_branch']==BRANCH
            and run['head_sha']==job['head_sha']==origin['head_sha']==pin['builder'],'wrong producer')
    required = ['Verify development sources and compile selected libraries',
                'Verify production module and native ZIP actions',
                'Verify resource membership and Apple asset compilation',
                'Collect original compiler and test evidence',
                'Compile and link the unsigned iPhone app and its extensions',
                'Preserve the verified unsigned application for the separate device packaging step',
                'Retain the unsigned device tree without signing or distribution',
                'Retain evidence even on a failed check']
    steps = [s for s in job['steps'] if s['name'] in required]
    require([s['name'] for s in steps]==required and all(s['status']=='completed' and
            s['conclusion']=='success' for s in steps),'missing application check')
    for actual, expected, group in [(item,pin,'input'),(evidence,pin['evidence'],'modules')]:
        require(actual['workflow_run']==origin and actual['expired'] is False
                and actual['name']=='jg2-'+group+'-50556289029-1'
                and (actual['id'],actual['size_in_bytes'],actual['digest'])==(
                    expected['id'],expected['bytes'],'sha256:'+expected['sha256']),'wrong artifact')


def extract(tree,destination):
    # The digest is pinned before any materialization. Only files and folders.
    names = set()
    size = 0
    with subprocess.Popen(['zstd','-qdc',str(tree)],stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout,mode='r|') as archive:
            for entry in archive:
                item = Path(entry.name)
                require(proof.artifacts.relative(entry.name) and item.parts[0]=='Telegram.app' and
                        (entry.isfile() or entry.isdir()) and item not in names,'unexpected app member')
                size += entry.size
                names.add(item)
                require(len(names)<=150000 and size<=4*1024**3,'oversized application')
                path = destination/item
                if entry.isdir():
                    path.mkdir(parents=True,exist_ok=True)
                else:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    with archive.extractfile(entry) as src,path.open('xb') as out:
                        shutil.copyfileobj(src,out)
                    path.chmod(0o755 if entry.mode&0o111 else 0o644)
        while proc.stdout.read(65536):
            pass
        require(proc.wait()==0,'interrupted application transfer')
    return destination/'Telegram.app'


def fetch(work):
    from continuity import baseline,download_pinned
    pin = task()
    api = 'repos/'+REPO+'/actions/'
    artifact, size = pin['evidence']['id'], pin['evidence']['bytes']
    verified_inspection(pin,baseline.gh_json(api+f"runs/{pin['run']}/attempts/{pin['attempt']}"),
                        baseline.gh_json(api+f"jobs/{pin['job']}"),baseline.gh_json(api+f"artifacts/{pin['id']}"),
                        baseline.gh_json(api+f"artifacts/{artifact}"))
    evidence = work/'evidence.zip'
    download_pinned(evidence,'evidence',artifact,size)
    device_replay.replay(pin,evidence,work/'replay')
    payload = work/'application.zip'
    download_pinned(payload,'alpha',pin['id'],pin['bytes'])
    require(checksum(payload)==pin['sha256'] and payload.stat().st_size==pin['bytes'],'invalid producer artifact')
    tree = work/'application.tar.zst'
    with zipfile.ZipFile(payload) as z:
        require(z.namelist()==[tree.name],'wrong intermediate')
        with z.open(tree.name) as src,tree.open('xb') as out:
            shutil.copyfileobj(src,out)
    require(checksum(tree)==pin['tree'],'different app tree')
    app = extract(tree,work/'Payload')
    images = inspect(app,pin)
    require(proof.artifacts.equal(images,proof.artifacts.load(work/'replay/app-verified.json')['bundles']),
            'inspected images differ from actual bundle contents')
    print('Revalidated the byte-identical result of the complete iOS link')


def inspect(app,pin):
    bundles = build.inspect(app)
    require(not list(app.rglob('*.mobileprovision')) and
            {k:v['sha256'] for k,v in bundles.items()}==pin['images'],'different application binaries')
    require(all(API_KEY not in plistlib.loads(f.read_bytes()) for f in
                [app/'Info.plist',*app.glob('PlugIns/*.appex/Info.plist')]),'unexpected configuration')
    return bundles


def add_compatibility(app,work):
    # Candidate 205 uses the keychain packaging step only. No
    # profiles, credentials or application state are present at this point.
    scripts = HERE.parent/'scripts'
    require(all(checksum(scripts/name)==digest for name,digest in SCRIPTS.items()),'different package helpers')
    sys.path.insert(0,str(scripts))
    import jerkgram_finalize_build126_keychain_package1 as keychain
    host = app/plistlib.loads((app/'Info.plist').read_bytes())['CFBundleExecutable']
    archive = work/'host-input.zip'
    # Minimize duplicate copies. The helper operates on the main app only.
    with zipfile.ZipFile(archive,'x') as out:
        for path in [app/'Info.plist',host]:
            out.write(path,path.relative_to(work).as_posix())
    keychain.package_ipa(archive)
    with zipfile.ZipFile(archive) as z:
        expected = {p.relative_to(work).as_posix() for p in (host,app/'Info.plist')}
        expected.update((app/'Frameworks'/name).relative_to(work).as_posix() for name in audit.ASSETS)
        require(len(z.infolist())==len(expected) and set(z.namelist())==expected,
                'unexpected packaging helper output')
        host.write_bytes(z.read(host.relative_to(work).as_posix()))
        for name,digest in audit.ASSETS.items():
            dest = app/'Frameworks'/name
            data = z.read(dest.relative_to(work).as_posix())
            require(len(data)>0 and not dest.exists(),'unexpected compatibility asset')
            with dest.open('xb') as f:
                f.write(data)
            dest.chmod(0o755)
            require(checksum(dest)==digest,'asset differs from the reference')


def sign_template(bundle,info,work):
    # Candidate 205 uses ad-hoc executable signatures. Leave the final Apple
    # provisioning and signing to the owner, with no imported keys here.
    expected = audit.template(info['CFBundleIdentifier'])
    entitlements = work/(bundle.name+'.entitlements')
    entitlements.write_bytes(plistlib.dumps(expected))
    executable = bundle/info['CFBundleExecutable']
    if (bundle/'_CodeSignature').exists():
        shutil.rmtree(bundle/'_CodeSignature')
    subprocess.run(['codesign','--force','--sign','-','--timestamp=none','--generate-entitlement-der',
                    '--entitlements',str(entitlements),str(executable)],check=True)
    parsed = subprocess.check_output(['codesign','--display','--entitlements',':-',str(executable)])
    audit.enforce(info['CFBundleIdentifier'],plistlib.loads(parsed))
    audit.enforce(info['CFBundleIdentifier'],audit.rights(executable.read_bytes()))


def prepare(work):
    pin = task()
    app = work/'Payload/Telegram.app'
    original = inspect(app,pin)
    add_compatibility(app,work)
    ready = build.inspect(app)
    require(ready[HOST]['uuid']==original[HOST]['uuid'] and
            ready[HOST]['imports']==original[HOST]['imports']+['@executable_path/Frameworks/'+n for n in audit.ASSETS],
            'unexpected change in application linkage')
    (work/'prepared.sha256').write_text(ready[HOST]['sha256'])
    print('Candidate 205 compatibility assets verified on the host only')


def package(work,output):
    pin = task()
    app = work/'Payload/Telegram.app'
    before = build.inspect(app)
    expected = dict(pin['images'])
    expected[HOST] = (work/'prepared.sha256').read_text()
    require({k:v['sha256'] for k,v in before.items()}==expected,'unexpected image in staging')
    config = build.credentials()
    _,value = config.validate_credentials(os.environ.pop('JERKGRAM_TELEGRAM_API_ID',None),
                                          os.environ.pop('JERKGRAM_TELEGRAM_API_HASH',None))
    require(value!='0'*32,'missing application configuration')
    # The tree bundler passes a shared work directory to postprocessors.
    # Run Telegram/BUILD's StripFramework once per private, verified file.
    # Keep Bazel outputs untouched and recheck all load commands afterwards.
    for suffix in build.FRAMEWORKS:
        record = before[HOST+'.'+suffix]
        binary = app/record['path']
        subprocess.run(['xcrun','strip','-ST',str(binary)],check=True)
        changed = build.executable(binary.read_bytes(),True)
        require(all(changed[k]==record[k] for k in ('uuid','imports','arch','platform')),
                'framework changed during stripping')
    for bundle in sorted((app/'PlugIns').glob('*.appex'))+[app]:
        path = bundle/'Info.plist'
        info = plistlib.loads(path.read_bytes())
        if bundle==app:
            info.update(CFBundleName=audit.BRAND,CFBundleDisplayName=audit.BRAND)
            info = audit.identity.identity(info,display=build.DISPLAY,technical=build.PRODUCT,build=build.NUMBER)
            for localized in app.glob('*.lproj/InfoPlist.strings'):
                try:
                    strings = plistlib.loads(localized.read_bytes())
                except plistlib.InvalidFileException:
                    strings = plistlib.loads(subprocess.check_output(
                        ['plutil','-convert','binary1','-o','-',str(localized)]))
                if 'CFBundleDisplayName' in strings or 'CFBundleName' in strings:
                    for k in ('CFBundleDisplayName','CFBundleName'):
                        if k in strings:
                            strings[k] = audit.BRAND
                    localized.write_bytes(plistlib.dumps(strings,fmt=plistlib.FMT_BINARY,sort_keys=False))
        info[API_KEY] = value
        path.write_bytes(plistlib.dumps(info,fmt=plistlib.FMT_BINARY,sort_keys=False))
        sign_template(bundle,info,work)
    ipa = work/audit.NAME
    with zipfile.ZipFile(ipa,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for file in sorted(app.rglob('*')):
            if file.is_file():
                z.write(file,file.relative_to(work).as_posix())
    meta = audit.identity.compare_package(app,ipa,**audit.OPTIONS)
    require(meta['staged_metadata_match'] is True,'metadata mismatch')
    receipt = audit.audit(ipa)
    require(all(v['uuid']==before[k]['uuid'] for k,v in receipt['bundles'].items()),'different linked binaries')
    if __package__:
        from . import check_native_files_candidate, inspect_widget_layout
    else:
        import check_native_files_candidate
        import inspect_widget_layout
    check_native_files_candidate.verify_ipa(ipa)
    require(inspect_widget_layout.gate(inspect_widget_layout.read_layout(ipa)), 'unsafe Widget layout')
    require(os.environ['ALPHA_208_PARENT']==pin['builder'],'not the original build parent')
    output.mkdir()
    shutil.copyfile(ipa,output/ipa.name)
    require(checksum(output/ipa.name)==receipt['sha256'],'incomplete copy')
    print('IPA SHA-256:',receipt['sha256'],'bytes:',receipt['bytes'])


if __name__=='__main__':
    root = Path(os.environ['RUNNER_TEMP'])/('alpha-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT'])
    task()
    if sys.argv[1:]==['prepare']:
        root.mkdir(mode=0o700)
        fetch(root)
        prepare(root)
    elif sys.argv[1:]==['package']:
        try:
            package(root,Path(os.environ['GITHUB_WORKSPACE'])/'alpha-output')
        finally:
            # Remove only this job's private, disposable, unpacked staging area.
            if root.parent==Path(os.environ['RUNNER_TEMP']) and not root.is_symlink():
                shutil.rmtree(root)
    else:
        raise ValueError('unsupported packaging mode')
