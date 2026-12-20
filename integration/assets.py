"""Inspect the real filegroups and run Apple's tools without requesting the application."""
from pathlib import Path
import json
import subprocess
import sys
import xml.etree.ElementTree as ET

import proof
sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'campaign02'))
from prepare import BAZEL, SOURCE, SCRATCH, EVIDENCE, write_json
from artifacts import require, regular, checksum, load

APP = '//Telegram:Telegram'
LIB = '//Telegram:Lib'
IMAGES = '//submodules/TelegramUI:TelegramUIAssets'
PRIMARY = 'JerkgramGlassReveal'


def owner(path):
    if path.startswith('submodules/TelegramUI/Images.xcassets/'):
        return IMAGES, LIB, 'data'
    if path.startswith('submodules/TelegramUI/Resources/'):
        return '//submodules/TelegramUI:TelegramUIResources', LIB, 'data'
    folder = Path(path).parts[2]
    if folder.endswith('.alticon'):
        return '//Telegram:'+folder[:-8], APP, 'alternate_icons'
    if folder.endswith('.icon'):
        return '//Telegram:'+folder[:-5]+'_icon', APP, 'app_icons'
    if folder == 'JerkgramGlassUIPreviews':
        return '//Telegram:'+folder, APP, 'resources'
    require(path == 'Telegram/Telegram-iOS/en.lproj/Localizable.strings', path)
    return '//Telegram:AppStringResources', APP, 'strings'


def graph(files):
    owners = {p:owner(p) for p in files}
    labels = sorted({APP, LIB, *(g for g, _, _ in owners.values())})
    output = EVIDENCE/'resource-graph.xml'
    with output.open('xb') as xml:
        subprocess.run([str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'output'),
                        'query','--output=xml','--noimplicit_deps','set('+' '.join(labels)+')'],
                       cwd=SOURCE, stdout=xml, check=True)
    rules = ET.parse(output).findall('rule')
    require(sorted(r.attrib['name'] for r in rules) == labels, 'unexpected resource owners')
    rules = {r.attrib['name']:r for r in rules}
    def edges(name, attr):
        return [v.attrib['value'] for v in rules[name].findall(f"list[@name='{attr}']/label")]
    require(LIB in edges(APP,'deps') and
            rules[APP].find("string[@name='primary_app_icon']").attrib['value'] == PRIMARY, 'application resources')
    for path, (group, package, kind) in owners.items():
        prefix = group.split(':')[0]
        name = prefix + ':' + path.removeprefix(prefix[2:]+'/')
        require(rules[group].attrib['class']=='filegroup' and edges(group,'srcs').count(name)==1 and
                edges(package,kind).count(group)==1, ('wrong resource owner', path))
    write_json(EVIDENCE/'resource-owners.json',owners)


def native(files):
    icons = SOURCE/'Telegram/Telegram-iOS'
    out = SCRATCH/'artwork'
    out.mkdir()
    plist = EVIDENCE/'icons.plist'
    command = ['xcrun','actool','--platform','iphoneos','--minimum-deployment-target','15.0',
               '--target-device','iphone','--target-device','ipad','--output-partial-info-plist',str(plist),
               '--app-icon',PRIMARY,'--alternate-app-icon','JerkgramGlassSolid','--alternate-app-icon','Telegram',
               '--compile',str(out),str(SOURCE/'submodules/TelegramUI/Images.xcassets'), str(SOURCE/'submodules/TelegramUI/Resources/SGNY.xcassets'),
               *(str(icons/(name+'.icon')) for name in (PRIMARY,'JerkgramGlassSolid','Telegram'))]
    subprocess.run(command,cwd=SOURCE,check=True)
    car = out/'Assets.car'
    inventory = json.loads(subprocess.check_output(['xcrun','assetutil','--info',str(car)]))
    require(any(i.get('Name')=='SGSnowflake' for i in inventory), 'missing snow texture')
    import gzip
    clips = sorted(p for p in files if p.endswith('.tgs'))
    require(len(clips)==70, 'missing decorations')
    for path in clips:
        with gzip.open(SOURCE/path) as stream:
            clip = json.load(stream)
        require(clip['op'] > clip.get('ip',0) and clip['fr']>0 and clip['layers'], path)
    names = sorted({v['Name'] for v in inventory if 'Name' in v and 'Jerkgram' in v['Name']})
    require(all(any(n.endswith('/'+leaf) or n==leaf for n in names) for leaf in ('Airplane','AboutPlane')), names)
    subprocess.run(['plutil','-lint',str(icons/'en.lproj/Localizable.strings')],check=True)
    pngs = sorted(p for p in files if p.endswith('.png'))
    # Force ImageIO to decode each alternate image and preview in disposable scratch.
    images = SCRATCH/'decoded'
    images.mkdir()
    require(len({Path(p).name for p in pngs}) == len(pngs), 'colliding image names')
    subprocess.run(['sips','-s','format','png',*pngs,'--out',str(images)],cwd=SOURCE,check=True)
    require(all((images/Path(p).name).stat().st_size > 32 for p in pngs), 'image decode')
    write_json(EVIDENCE/'artwork.json',dict(files=files,command=command,assets=checksum(car),
               icons=checksum(plist),settings=names,pngs=len(pngs)))


if __name__ == '__main__':
    manifest = load(EVIDENCE/'verified.json')
    require(manifest == load(Path(__file__).with_name('source.json')), 'unverified source')
    files = {p:manifest['files'][p] for p,(kind,_) in proof.catalog().items() if kind=='resource'}
    require(len(files)==159 and all(checksum(regular(SOURCE,p)) == v for p,v in files.items()), 'asset drift')
    try:
        graph(files)
    finally:
        native(files)
