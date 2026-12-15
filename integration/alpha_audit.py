"""Read the actual Alpha package, including embedded XML entitlements, without installing it."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import stat
import struct
import sys
import zipfile

if __package__:
    from . import alpha_build as build
else:
    import alpha_build as build

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'identity/tools/jg-development' if (HERE/'identity').is_dir() else HERE.parent))
import release_identity as identity

HOST = build.HOST
TEAM = 'JGALPHA001'  # unsigned personal-signing template, never a distribution team
GROUP = 'group.'+HOST
BRAND = 'Jerkgram Alpha'
NAME = 'Jerkgram-2.0.0-Alpha1-Build'+build.NUMBER+'.ipa'
OPTIONS = dict(bundle_id=HOST,display=build.DISPLAY,technical=build.PRODUCT,build=build.NUMBER)
ASSETS = {'sideloadKeychainFix.dylib':'f8d81929c4de5799c9f5cb5b3e7d7410a7374224bef63afe88128f66fc351d79',
          'FilePickerFix.dylib':'ece2756a52ee34110b3a0252008cce3cd58b359d7571edd080032e064bf0cc7a'}
APP_GROUPS = 'com.apple.security.application-groups'
KEY_GROUPS = 'keychain-access-groups'
DEVELOPER = 'com.apple.developer.team-identifier'
require = build.require


def template(identifier, prefix=TEAM, team=TEAM):
    require(identifier in {HOST}|{HOST+'.'+s for s in build.EXTENSIONS},'not an Alpha executable')
    app = prefix+'.'+identifier
    # App Group sharing includes the group's Keychain scope. The additional
    # private scope used by PasscodeCore belongs exclusively to the host.
    result = {'application-identifier':app, DEVELOPER:team, APP_GROUPS:[GROUP],
              KEY_GROUPS:[app], 'get-task-allow':False}
    if identifier==HOST:
        result['aps-environment'] = 'production'
    return result


def validate_group(name):
    stable = GROUP.removesuffix('.alpha')
    require(re.fullmatch(r'group\.[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*',name) and name!=stable
            and (not name.startswith(stable+'.') or name.startswith(GROUP)), 'unsafe personal App Group')


def profile_group(archive, folder, parent):
    # Profiles are routing hints only. Compare the choice with actual XML
    # and DER entitlements on every executable, never grant from the profile.
    def select(path):
        name = path+'/embedded.mobileprovision'
        if name not in archive.namelist():
            return None
        data = archive.read(name)
        start = data.find(b'<plist')
        end = data.find(b'</plist>',start)
        require(0<=start<end,'unreadable personal profile')
        groups = plistlib.loads(data[start:end+8])['Entitlements'][APP_GROUPS]
        require(isinstance(groups,list) and all(isinstance(s,str) for s in groups),'profile group types')
        names = set(groups)-{''}
        if GROUP in names:
            return GROUP
        roles = [n for n in names if n.endswith('.1')]
        if len(roles)==1:
            return roles[0]
        return next(iter(names)) if len(names)==1 else None
    host = select(parent) or GROUP
    require(folder==parent or select(folder) in (None,host),'conflicting personal profiles')
    validate_group(host)
    return host


def enforce(identifier, actual, *, personal=False, group=GROUP):
    require(isinstance(actual,dict),'missing entitlements')
    if not personal:
        require(json.dumps(actual,sort_keys=True)==json.dumps(template(identifier),sort_keys=True),
                'different Alpha entitlements for '+identifier)
    else:
        prefix = actual['application-identifier'].split('.')[0]
        team = actual[DEVELOPER]
        require(all(p!=TEAM and re.fullmatch('[A-Z0-9]{10}',p) for p in (prefix,team)), 'unreplaced team or prefix')
        validate_group(group)
        expected = template(identifier,prefix,team)
        expected[APP_GROUPS] = [group]
        require(all(actual.get(k)==expected[k] for k in ('application-identifier',APP_GROUPS,KEY_GROUPS,DEVELOPER)),
                'wrong Alpha identifier, container or private group')
        require(not actual.keys()-expected.keys() and type(actual.get('get-task-allow',False)) is bool and
                actual.get('aps-environment','production') in ('development','production'),'unexpected capabilities')
    return actual[DEVELOPER],actual['application-identifier'].split('.')[0]


def entitlement_der(grants):
    """Match codesign version 1 for the exact value types allowed in Alpha."""
    def field(tag, data):
        n = len(data)
        size = n.to_bytes((n.bit_length()+7)//8,'big')
        length = bytes([n]) if n<128 else bytes([128+len(size)])+size
        return bytes([tag])+length+data

    def encode(value):
        if isinstance(value,str):
            return field(0x0c,value.encode())
        if isinstance(value,bool):
            return field(0x01,b'\xff' if value else b'\0')
        require(isinstance(value,list) and all(isinstance(s,str) for s in value),'unsupported Alpha grant')
        return field(0x30,b''.join(map(encode,value)))

    require(isinstance(grants,dict),'invalid Alpha grants')
    pairs = b''.join(field(0x30,encode(k)+encode(grants[k])) for k in sorted(grants))
    return field(0x70,b'\x02\x01\x01'+field(0xb0,pairs))


def rights(image, *, library=False):
    """Read LC_CODE_SIGNATURE's embedded plist. Never infer rights from Info.plist."""
    count,size = struct.unpack_from('<II',image,16)
    at = 32
    signatures = []
    for _ in range(count):
        kind,n = struct.unpack_from('<II',image,at)
        require(n>=8 and at+n<=32+size,'bad image load commands')
        if kind==0x1d:
            require(n==16,'bad signature command')
            signatures.append(struct.unpack_from('<II',image,at+8))
        at += n
    require(at==32+size and len(signatures)<=1,'ambiguous signature')
    if not signatures:
        return None
    start,limit = signatures[0]
    magic,length,count = struct.unpack_from('>III', image, start)
    require(magic==0xfade0cc0 and 12+count*8<=length<=limit and start+limit<=len(image),'invalid embedded signature')
    slots = {}
    for idx in range(count):
        slot,offset = struct.unpack_from('>II',image,start+12+8*idx)
        require(slot not in slots and 12+count*8<=offset<=length-8,'ambiguous signature slot')
        tag,n = struct.unpack_from('>II',image,start+offset)
        require(8<=n<=length-offset,'truncated signature slot')
        slots[slot] = (tag,image[start+offset+8:start+offset+n])
    require(0 in slots,'no code directory')
    if 5 not in slots and 7 not in slots:
        return None
    if library and 5 in slots and slots[5][0]==0xfade7171 and 7 not in slots:
        # The pinned FilePickerFix contains an empty XML dictionary.
        require(plistlib.loads(slots[5][1])=={},'unexpected library entitlement')
        return None
    require(5 in slots and slots[5][0]==0xfade7171 and 7 in slots and slots[7][0]==0xfade7172,
            'missing entitlement representation')
    grants = plistlib.loads(slots[5][1])
    require(entitlement_der(grants)==slots[7][1],'XML and DER entitlements disagree or unsupported DER')
    return grants


def check_library(data):
    # Build203 includes a single-slice universal arm64 library and a thin one.
    if data[:4]==b'\xca\xfe\xba\xbe':
        _,count,cpu,_,offset,size,_ = struct.unpack_from('>7I',data)
        require(count==1 and cpu==0x100000c and 28<=offset and offset+size<=len(data),'wrong library slices')
        data = data[offset:offset+size]
    magic,cpu,_,kind = struct.unpack_from('<4I',data)
    require((magic,cpu,kind)==(0xfeedfacf,0x100000c,6),'not an arm64 shared library')
    require(rights(data,library=True) in (None,{}),'unexpected library capabilities')


def audit(path, *, personal=False):
    info = identity.check_package(path,**OPTIONS)
    require(len(info['bundles'])==13,'incomplete executable topology')
    result, teams, bindings, containers = {},set(),set(),set()
    host_imports = {'@executable_path/Frameworks/'+n for n in ASSETS}
    private_value = None
    with zipfile.ZipFile(path) as archive:
        files = set(archive.namelist())
        require(archive.testzip() is None and len(files)==len(archive.infolist()),'damaged or duplicate ZIP')
        parent = str(Path(info['bundles'][HOST]['plist']).parent)
        require({name for name in files if name.endswith('.dylib')}==
                {parent+'/Frameworks/'+n for n in ASSETS},'unexpected embedded libraries')
        for filename in files:
            parts = Path(filename).parts
            require(parts and parts[0]=='Payload' and '..' not in parts and '\\' not in filename,
                    'unsafe package path')
            require(personal or not filename.endswith('.mobileprovision'),'unexpected profile in signing template')
            if len(parts)==4 and parts[2].endswith('.lproj') and parts[3]=='InfoPlist.strings':
                strings = plistlib.loads(archive.read(filename))
                require(all(strings.get(k,BRAND)==BRAND for k in ('CFBundleDisplayName','CFBundleName')),
                        'wrong localized application name')
        for key,bundle in info['bundles'].items():
            folder = str(Path(bundle['plist']).parent)
            plist = plistlib.loads(archive.read(bundle['plist']))
            code = folder+'/'+bundle['executable']
            require(archive.getinfo(code).external_attr>>16 & stat.S_IXUSR,'nonexecutable binary')
            data = archive.read(code)
            for encoding in ('utf-8','utf-16le'):
                # The group contains the same base as the bundle. Reject the
                # stable host, its extensions and its group, allowing only Alpha.
                base = 'com.jerkgram.ios'.encode(encoding)
                allowed = HOST.encode(encoding)
                require(data.count(base)==data.count(allowed),'stable container literal')
            framework = bundle['kind']=='FMWK'
            image = build.executable(data,framework)
            grants = rights(data,library=framework)
            row = dict(kind=bundle['kind'],path=code,sha256=image['sha256'],uuid=image['uuid'])
            imports = [n for n in image['imports'] if n in host_imports]
            if key==HOST:
                require(set(imports)==host_imports and len(imports)==len(host_imports),'missing host compatibility assets')
                require(plist['CFBundleDisplayName']==BRAND and plist['CFBundleName']==BRAND, 'wrong Alpha display name')
                require(plist['CFBundleIcons']['CFBundlePrimaryIcon']['CFBundleIconName']=='JerkgramGlassReveal',
                        'unexpected application icon')
                require({v['CFBundleURLName'] for v in plist['CFBundleURLTypes']}=={HOST,HOST+'.compatibility'},
                        'wrong URL identity')
                require(set(plist['BGTaskSchedulerPermittedIdentifiers'])=={HOST+'.'+s for s in ('refresh','cleanup','upload.*')},
                        'wrong background task identity')
                for leaf,digest in ASSETS.items():
                    asset = archive.read(folder+'/Frameworks/'+leaf)
                    require(personal or hashlib.sha256(asset).hexdigest()==digest,'unapproved compatibility asset')
                    check_library(asset)
                    require(b'com.jerkgram.ios' not in asset,'hardcoded client in compatibility asset')
            else:
                require(not imports,'host asset used outside the application')
            if framework:
                require(grants in (None,{}) and build.API_KEY not in plist,'capabilities or package configuration on framework')
            else:
                require(key==HOST or key.rpartition('.')[0]==HOST,'wrong extension host')
                group = profile_group(archive,folder,parent) if personal else GROUP
                teams.add(enforce(key,grants,personal=personal,group=group))
                containers.add(group)
                row.update(entitlements=grants)
                bindings.add(grants['application-identifier'])
                value = plist.get(build.API_KEY)
                require(isinstance(value,str) and re.fullmatch('[a-f0-9]{32}',value) and value!='0'*32
                        and (private_value is None or value==private_value),'missing or inconsistent app configuration')
                private_value = value
            result[key] = row
        require(len(teams)==1 and len(bindings)==7,'mixed teams or colliding Alpha applications')
    require(len(containers)==1,'mixed app groups')
    return dict(bundles=result,app_group=containers.pop(),sha256=build.checksum(path),bytes=path.stat().st_size,
                template=not personal,distribution=False)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ipa',type=Path)
    parser.add_argument('--personal',action='store_true',help='check identifiers and group isolation after owner signing')
    args = parser.parse_args()
    summary = audit(args.ipa,personal=args.personal)
    print(json.dumps(summary,indent=2))
    print('Bundle and group checks only. Apple trust, profiles and installed behaviour require separate checks.')
