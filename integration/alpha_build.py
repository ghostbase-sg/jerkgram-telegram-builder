"""Build the isolated, unsigned arm64 application tree. No signing material or IPA."""
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
HOST = 'com.jerkgram.ios.alpha'
DISPLAY, PRODUCT, NUMBER = '2.0.0 Alpha 1','2.0.0','206'
OWNER = 'submodules/BuildConfig/Sources/BuildConfig.m'
APP = '//Telegram:Telegram'
API_KEY = 'JerkgramTelegramAPIHash'
FRAMEWORKS = ('MtProtoKit','SwiftSignalKit','Postbox','TelegramCore','TelegramUI','WidgetRuntimeFramework')
EXTENSIONS = ('BroadcastUpload','SiriIntents','NotificationContent','NotificationService','Share','Widget')
API_ANCHOR = '_apiHash = @(APP_CONFIG_API_HASH);'
# Same configuration binding as Build203, applied only in this throwaway build.
BINDING = '''id packagedHash = [[NSBundle mainBundle] objectForInfoDictionaryKey:@"JerkgramTelegramAPIHash"];
        _apiHash = [packagedHash isKindOfClass:[NSString class]] && [packagedHash length] == 32
            ? packagedHash : @(APP_CONFIG_API_HASH);'''


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checksum(path):
    with path.open('rb') as f:
        digest = hashlib.sha256()
        for block in iter(lambda: f.read(1024**2), b''):
            digest.update(block)
        return digest.hexdigest()


def credentials():
    scripts = HERE.parent/'scripts'
    helper = scripts/'apply_jerkgram_build124_telegram_api_credentials1.py'
    require(checksum(helper)=='337a4b7f0024f80dbf2b76aee6c30c4e3342f681dd98d5f230f456b12702ded7',
            'changed product configuration helper')
    sys.path.insert(0,str(scripts))
    import apply_jerkgram_build124_telegram_api_credentials1 as config
    return config


def prepare_rules(root):
    # Same reviewed device build preparation as Build203, scoped to this
    # throwaway checkout only. The helper also verifies the gitlink and blob.
    scripts = HERE.parent/'scripts'
    helper = scripts/'prepare_jg13_build_rules.py'
    require(__debug__ and checksum(helper)=='658ba02aa9c04c824132335305d6e7a2cd24bc43561e225eb394621d2c105b95',
            'changed Build203 rule preparation')
    sys.path.insert(0,str(scripts))
    import prepare_jg13_build_rules as rules
    rules.SOURCE = root/'build-system/bazel-rules/rules_apple'
    rules.main()
    path = rules.SOURCE/rules.RELATIVE
    digest = checksum(path)
    require(digest=='22a8904bb0fe067126071d285a20d9dd7dfe1c048d0b18a194807348d30a1284',
            'unexpected prepared rules')
    return path,digest


def cache_options(build, root):
    flags = build.cache_flags('public',root,'')
    for key in ('remote_cache','remote_executor','experimental_remote_downloader','bes_backend'):
        prefix = '--'+key+'='
        require([v for v in flags if v.startswith(prefix)]==[prefix],'expected a disk-only build')
    require([v for v in flags if v.startswith('--disk_cache=')]==['--disk_cache='+str(root)],'wrong device cache')
    return flags


def public_config(root, signed, config):
    directory = root/'build-input/configuration-repository'
    require({p.name for p in directory.iterdir()}=={'MODULE.bazel','BUILD.bazel','variables.bzl'},
            'unexpected input repository')
    template = root/'build-system/example-configuration'
    (directory/'BUILD.bazel').unlink()
    for path in template.rglob('*'):
        if path.is_file() and path.name in ('BUILD','BUILD.bazel'):
            target = directory/path.relative_to(template)
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,target)
    (directory/'MODULE.bazel').write_text('module(name = "build_configuration", version = "0.0.0")\n')
    text = (template/'variables.bzl').read_text()
    original = 'telegram_bundle_id = "ph.telegra.Telegraph"'
    require(text.count(original)==1,'bundle id owner')
    text = text.replace(original,'telegram_bundle_id = "'+HOST+'"')
    text = config.patch_variables(text,config.EXPECTED_API_ID,'0'*32)
    (directory/'variables.bzl').write_text(text+'\ntelegram_bazel_path = "."\ntelegram_use_xcode_managed_codesigning = False\n')
    file = root/OWNER
    require(checksum(file)==signed['files'][OWNER] and file.read_text().count(API_ANCHOR)==1,'wrong BuildConfig input')
    file.write_text(file.read_text().replace(API_ANCHOR,BINDING))
    require(hashlib.sha256(file.read_bytes().replace(BINDING.encode(),API_ANCHOR.encode())).hexdigest()
            ==signed['files'][OWNER],'configuration changed unrelated code')
    return dict(files={**signed['files'],OWNER:checksum(file)},variables=checksum(directory/'variables.bzl'))


def storage_config(root, actual):
    """Apply the exact reviewed overlay only to a disposable Alpha checkout."""
    import json
    patch = HERE/'alpha-storage.patch'
    resolver = HERE/'AlphaAppGroup.swift'
    manifest = json.loads((HERE/'alpha-storage.json').read_text())
    inputs = manifest['files']
    policy = 'submodules/TelegramCore/Sources/AccountManager/AccountManagerPreservingOpenPolicy.swift'
    require({k for k,v in inputs.items() if v['before'] is None}=={policy}
            and not os.path.lexists(root/policy)
            and checksum(patch)==manifest['patch'] and checksum(resolver)==manifest['resolver']
            and all(not (root/k).is_symlink() and checksum(root/k)==v['before']
                    for k,v in inputs.items() if k!=policy),'unreviewed storage inputs')
    names = subprocess.check_output(['git','apply','--numstat',str(patch)],cwd=root,text=True).splitlines()
    require([n.split('\t')[-1] for n in names]==sorted(inputs),'unexpected patch scope')
    subprocess.run(['git','apply','--whitespace=error',str(patch)],cwd=root,check=True)
    require(all(checksum(root/k)==v['after'] for k,v in inputs.items()),'unexpected storage configuration')
    module = root/'JerkgramAlphaStorage'
    module.mkdir()
    shutil.copyfile(resolver,module/resolver.name)
    (module/'BUILD').write_text("""load("@build_bazel_rules_swift//swift:swift.bzl", "swift_library")

swift_library(
    name = "JerkgramAlphaStorage",
    module_name = "JerkgramAlphaStorage",
    srcs = ["AlphaAppGroup.swift"],
    copts = ["-warnings-as-errors"],
    visibility = ["//visibility:public"],
)
""")
    actual['storage'] = manifest
    actual['files'].update({k:v['after'] for k,v in inputs.items()})
    actual['files'].update({str(p.relative_to(root)):checksum(p) for p in module.iterdir()})


def executable(data, framework):
    # The app target has exactly one device slice. Reject simulator/Catalyst,
    # object files, truncated load commands and unresolved platform identity.
    magic,cpu,_,kind,count,size,_,_ = struct.unpack_from('<8I',data)
    require((magic,cpu,kind)==(0xfeedfacf,0x100000c,6 if framework else 2) and 32+size<len(data),'Mach-O type')
    platforms, uuids, imports = [],[],[]
    pos = 32
    for _ in range(count):
        cmd,length = struct.unpack_from('<II',data,pos)
        require(length>=8 and pos+length<=32+size,'bad load command')
        if cmd==0x32:
            require(length>=24,'short build version')
            platforms.append(struct.unpack_from('<I',data,pos+8)[0])
        if cmd==0x1b and length==24:
            uuids.append(data[pos+8:pos+24].hex())
        if cmd in (0xc,0x80000018,0x8000001f,0x80000023):
            offset = struct.unpack_from('<I',data,pos+8)[0]
            require(24<=offset<length,'bad dylib path')
            imports.append(data[pos+offset:pos+length].split(b'\0')[0].decode())
        pos += length
    require(pos==32+size and platforms==[2] and len(uuids)==1,'not a linked iOS device executable')
    return dict(arch='arm64',platform='iOS',uuid=uuids[0],imports=imports,sha256=hashlib.sha256(data).hexdigest())


def inspect(app):
    require(app.is_dir() and not app.is_symlink() and app.suffix=='.app','expected an app tree')
    bundles = {HOST:('.app','APPL')}
    bundles.update({HOST+'.'+s:('.appex','XPC!') for s in EXTENSIONS})
    bundles.update({HOST+'.'+s:('.framework','FMWK') for s in FRAMEWORKS})
    entries = {}
    for folder in [app]+sorted(p for p in app.rglob('*') if p.suffix in ('.app','.appex','.framework')):
        info = plistlib.loads((folder/'Info.plist').read_bytes())
        key = info['CFBundleIdentifier']
        require(bundles.get(key)==(folder.suffix,info['CFBundlePackageType']) and key not in entries,
                ('unexpected or duplicate bundle',key))
        require(folder==app or folder.parent==app/('Frameworks' if folder.suffix=='.framework' else 'PlugIns'),
                'misplaced bundle')
        require(info['CFBundleShortVersionString']=='13.5' and info['CFBundleVersion']==NUMBER,'version drift')
        if folder==app:
            require(type(info.get('JerkgramReleaseMetadataVersion')) is int
                    and info['JerkgramReleaseMetadataVersion']==1,'missing product marker')
        name = info['CFBundleExecutable']
        require(name==Path(name).name and name not in ('','.','..'),'executable name')
        binary = folder/name
        require(binary.is_file() and not binary.is_symlink(),'missing binary')
        entries[key] = dict(path=str(binary.relative_to(app)),**executable(binary.read_bytes(),folder.suffix=='.framework'))
    require(entries.keys()==bundles.keys() and len({v['uuid'] for v in entries.values()})==13,'incomplete application')
    for record in entries.values():
        for dep in record['imports']:
            if dep.startswith('@rpath/') and '.framework/' in dep:
                require((app/'Frameworks'/dep[7:]).is_file(),('unresolved embedded framework',dep))
    return entries


def main():
    sys.path[:0] = [str(HERE.parent/'campaign02'),str(HERE.parent/'tools/jg-build')]
    from prepare import SOURCE, SCRATCH, EVIDENCE, BAZEL, write_json
    import build
    import proof
    from compact import read_actions
    require(__debug__ and os.environ['GITHUB_REF']=='refs/heads/infra/jg2-campaign02-apple','wrong route')
    signed = proof.artifacts.load(EVIDENCE/'verified.json')
    require(signed==proof.artifacts.load(HERE/'source.json') and
            signed['head']=='69ede804806653debe7ea2047dccf851ad783b4d','unapproved candidate')
    actual = public_config(SOURCE,signed,credentials())
    require(actual['files'][OWNER]=='a1c654b4e11ffe4fb2b92bf23b0e6fbd56b5923610801e3847986033b333c404'
            and actual['variables']=='ef02ad93fba6e1a1a6f60e6b0d938bd944d648d1aac2367fd42a612f7802a5b9',
            'changed Alpha configuration')
    build.check_public(SOURCE,os.environ)
    storage_config(SOURCE,actual)
    rules_path,actual['rules'] = prepare_rules(SOURCE)
    write_json(EVIDENCE/'alpha-inputs.json',actual)
    def verify():
        require(checksum(rules_path)==actual['rules'] and all(checksum(SOURCE/k)==v for k,v in actual['files'].items()) and
                checksum(SOURCE/'build-input/configuration-repository/variables.bzl')==actual['variables'],'input drift')
    verify()
    start = [str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'output')]
    run = proof.bazel.invocation()
    flags = ['-c','opt','--ios_multi_cpus=arm64','--check_direct_dependencies=off',
             '--//Telegram:disableExtensions=false','--//Telegram:disableProvisioningProfiles=true',
             '--//Telegram:embedWatchApp=false','--features=disable_legacy_signing','--define=buildNumber='+NUMBER,
             # The archive postprocessor expects an archive root and is a
             # shell fragment. Apply the same strip -ST to each linked framework
             # only during staging, outside the shared tree artifact.
             '--//Telegram:disableStripping=true','--define=apple.experimental.tree_artifact_outputs=1','--jobs=6','--keep_going','--materialize_param_files',
             '--experimental_ui_max_stdouterr_bytes=10485760',*cache_options(build,SCRATCH/'seed')]
    require(build.RELEASE_PUBLIC_FLAGS<=set(flags),'signing configuration')
    log = EVIDENCE/'app.zst'
    events = EVIDENCE/'app.jsonl'
    when = time.monotonic()
    try:
        proc = subprocess.run(start+['build',*flags,*proof.bazel.flags(run,events),
                              '--execution_log_compact_file='+str(log),APP],cwd=SOURCE)
        result = dict(exit=proc.returncode,seconds=time.monotonic()-when,invocation=run,flags=flags,
                      free=shutil.disk_usage(SCRATCH).free,head=signed['head'],target=APP,bundle=HOST)
        write_json(EVIDENCE/'app-process.json',result)
        proc.check_returncode()
        verify()
        completed,_ = proof.bazel.read(events,run,[APP],0)
        require(dict(completed)=={APP:True},'unconfirmed application build')
        actions = read_actions(log)
        links = [a for a in actions if a['mnemonic'] in ('ObjcLink','CppLink') and a['target'].startswith('//Telegram:')]
        write_json(EVIDENCE/'app-links.json',links)
        require(any(a['target']==APP for a in links),'no application linker action')
        app = SOURCE/'bazel-bin/Telegram/Telegram.app'
        report = inspect(app)
        require(not list(app.rglob('*.mobileprovision')) and not any(
            API_KEY in plistlib.loads(f.read_bytes()) for f in [app/'Info.plist',*app.glob('PlugIns/*.appex/Info.plist')]),
            'unexpected packaging input')
        receipt = dict(result,actions=len(actions),disk_hits=sum(a['cache_hit'] for a in actions),
                       links=len(links),bundles=report,builder=os.environ['GITHUB_SHA'],
                       source_run=os.environ['GITHUB_RUN_ID'],attempt=os.environ['GITHUB_RUN_ATTEMPT'])
        write_json(EVIDENCE/'app-verified.json',receipt)
        print('Application and all 13 arm64 Mach-O images verified before packaging',flush=True)
    finally:
        subprocess.run(start+['shutdown'],cwd=SOURCE,check=False,timeout=120)


if __name__=='__main__':
    main()
