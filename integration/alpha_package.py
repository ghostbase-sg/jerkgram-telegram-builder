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
    from . import alpha_audit as audit, alpha_build as build, proof
else:
    import alpha_audit as audit
    import alpha_build as build
    import proof

require, checksum, HOST, HERE, API_KEY = build.require, build.checksum, build.HOST, build.HERE, build.API_KEY

REPO = 'ghostbase-sg/jerkgram-telegram-builder'
BRANCH = 'infra/jg2-campaign02-apple'
WORKFLOW = '.github/workflows/jg2-alpha.yml'
# Public certificate for the one-time transfer. The decryption key never enters CI.
CERT = HERE/'alpha-recipient.txt'
CERT_SHA = '135c88738f76db1318a694534fb40dca1fa18eb8bac75856cb08f80e42cdd32d'
SCRIPTS = {
    'jerkgram_finalize_build126_keychain_package1.py':'16a46d04689e33e5184ddfb424bc9999ce8c366a4f5c0daa88a8171c09b7deca',
    'jerkgram_finalize_build128_file_picker_package1.py':'e4689e297537b1b956fb6926c5ddcaea4fcb4dd9f0ddf0195d75be1c4d5fac89'
}
PIN = HERE/'alpha-application.json'


def task():
    require(__debug__ and os.environ['GITHUB_REPOSITORY']==REPO and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH
            and checksum(CERT)==CERT_SHA,'unexpected Alpha packaging route')
    pin = proof.artifacts.load(PIN)
    require(pin['candidate']==proof.artifacts.load(HERE/'source.json')['head']
            and pin['build_tool']==checksum(HERE/'alpha_build.py'),'different sources or build step')
    return pin


def authorize(pin,run,job,item):
    origin = item['workflow_run']
    require(run['id']==job['run_id']==origin['id']==pin['run'] and run['run_attempt']==job['run_attempt']==1
            and run['event']=='push' and run['path']==WORKFLOW and job['name']=='alpha' and job['id']==pin['job']
            and run['repository']['full_name']==run['head_repository']['full_name']==REPO
            and run['head_branch']==job['head_branch']==origin['head_branch']==BRANCH
            and run['head_sha']==job['head_sha']==origin['head_sha']==pin['builder']
            and job['status']==run['status']=='completed' and job['conclusion']==run['conclusion']=='success'
            and origin['repository_id']==origin['head_repository_id']==1237883391
            and not item['expired'] and item['name']==f"jg2-input-{pin['run']}-1"
            and (item['id'],item['size_in_bytes'],item['digest'])==(pin['id'],pin['bytes'],'sha256:'+pin['sha256']),
            'wrong application producer')
    required = ['Verify the public base, tools and dependencies',
                'Verify the Foundation patch and all production prerequisites',
                'Restore complete device history and verified Postbox increment',
                'Compile link and inspect the complete iPhone application',
                'Retain the intermediate tree with synthetic configuration',
                'Preserve the compiled tree for independent verification and packaging',
                'Retain the original application build evidence']
    steps = [s for s in job['steps'] if s['name'] in required]
    require([s['name'] for s in steps]==required and all(s['status']=='completed' and s['conclusion']=='success' for s in steps),
            'application did not complete successfully')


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
    authorize(pin,baseline.gh_json(api+f"runs/{pin['run']}/attempts/1"),
              baseline.gh_json(api+f"jobs/{pin['job']}"),baseline.gh_json(api+f"artifacts/{pin['id']}"))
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
    inspect(app,pin)
    print('Revalidated the byte-identical result of the complete iOS link')


def inspect(app,pin):
    bundles = build.inspect(app)
    require(not list(app.rglob('*.mobileprovision')) and
            {k:v['sha256'] for k,v in bundles.items()}==pin['images'],'different application binaries')
    require(all(API_KEY not in plistlib.loads(f.read_bytes()) for f in
                [app/'Info.plist',*app.glob('PlugIns/*.appex/Info.plist')]),'unexpected configuration')
    return bundles


def add_compatibility(app,work):
    # Use only the two previously reviewed Build203 package operations. No
    # profiles, credentials or application state are present at this point.
    scripts = HERE.parent/'scripts'
    require(all(checksum(scripts/name)==digest for name,digest in SCRIPTS.items()),'different package helpers')
    sys.path.insert(0,str(scripts))
    import jerkgram_finalize_build126_keychain_package1 as keychain
    import jerkgram_finalize_build128_file_picker_package1 as picker
    host = app/plistlib.loads((app/'Info.plist').read_bytes())['CFBundleExecutable']
    archive = work/'host-input.zip'
    # Minimize duplicate copies. Both helpers operate on the main app only.
    with zipfile.ZipFile(archive,'x') as out:
        for path in [app/'Info.plist',host]:
            out.write(path,path.relative_to(work).as_posix())
    keychain.package_ipa(archive)
    picker.package_file_picker(archive)
    with zipfile.ZipFile(archive) as z:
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
    # Build203 uses ad-hoc executable signatures. Leave the final Apple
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
    print('Build203 compatibility assets verified on the host only')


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
    # For this single handoff, preserve the original ZIP member timestamps.
    # No edits to the compiled images or to the owner's signature template.
    import time
    seconds = (
        '0000000110000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'
        '0000000000001020202021111111111111111111111111111111111111111121111111111210000000000000000003000000'
        '0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'
        '0000000000000000000000000000000000000000000000000000000000000000000000000022212221111111111111111111'
        '2222333331333100000000000000000000000000000000000000000000000000000000000000000000300000000000000000'
        '0000000000000000000000000000000000000000000000000000000030000000000000000000000000000000000000000000'
        '0000000000000000000000000000000000000000000000000000000000000000000131000011100000000000011100000000'
        '0000000000000000000000000000000000000000000000000111111111000000000011100000000000000011100000000001'
        '1100131000000000000000001110111000111000000000000000000000000000000000000000000000111000111000000000'
        '0000000000000000000000000000000000000000000000000000000000000000000000000000000000000001111111110000'
        '0000000000'
    )
    members = [file for file in sorted(app.rglob('*')) if file.is_file()]
    require(len(members)==len(seconds),'different Alpha file list')
    for file,offset in zip(members,seconds):
        stamp = time.mktime((2026,12,15,10,23,int(offset)*2,0,0,-1))
        os.utime(file,(stamp,stamp))
    ipa = work/audit.NAME
    with zipfile.ZipFile(ipa,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for file in sorted(app.rglob('*')):
            if file.is_file():
                z.write(file,file.relative_to(work).as_posix())
    meta = audit.identity.compare_package(app,ipa,**audit.OPTIONS)
    require(meta['staged_metadata_match'] is True,'metadata mismatch')
    receipt = audit.audit(ipa)
    require(all(v['uuid']==before[k]['uuid'] for k,v in receipt['bundles'].items()),'different linked binaries')
    require(os.environ['GITHUB_RUN_ATTEMPT']=='1' and pin['run']==49500796673 and
            os.environ['ALPHA_204_PARENT']=='8b0100488998d998648912c6a9bd50b7f3fe8964','not the one-time transfer')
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
