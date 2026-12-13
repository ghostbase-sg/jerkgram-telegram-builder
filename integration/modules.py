import os, json, re, subprocess, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'campaign02'))
from prepare import SOURCE, EVIDENCE, SCRATCH, BAZEL, OFFICIAL, sha, write_json
from compact import read_actions
manifest = json.loads((here/'source.json').read_text())
assert manifest['base']==OFFICIAL and sha(here/'source.patch')==manifest['patch']
def git(*args):
    return subprocess.check_output(['git',*args],cwd=SOURCE,text=True).splitlines()
git('apply','--index',str(here/'source.patch'))
assert set(git('diff','--cached','--name-only'))==set(manifest['files'])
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
allowed=['//Telegram:ShareExtensionLib', '//Telegram:WidgetExtensionLib', '//submodules/AccountContext:AccountContext', '//submodules/Camera/CameraNeo:CameraNeo', '//submodules/ChatListUI:ChatListUI', '//submodules/Display:Display', '//submodules/ItemListUI:ItemListUI', '//submodules/LegacyMediaPickerUI:LegacyMediaPickerUI', '//submodules/Media/ConvertOpusToAAC:ConvertOpusToAAC', '//submodules/Media/LocalAudioTranscription:LocalAudioTranscription', '//submodules/MediaPlayer:UniversalMediaPlayer', '//submodules/PeerInfoAvatarListNode:PeerInfoAvatarListNode', '//submodules/Postbox:Postbox', '//submodules/SettingsUI:SettingsUI', '//submodules/TelegramCallsUI:TelegramCallsUI', '//submodules/TelegramCore:TelegramCore', '//submodules/TelegramUI/Components/Calls/CallScreen:CallScreen', '//submodules/TelegramUI/Components/Chat/ChatHistoryEntry:ChatHistoryEntry', '//submodules/TelegramUI/Components/Chat/ChatInputDictationEngine:ChatInputDictationEngine', '//submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode:ChatMessageDateAndStatusNode', '//submodules/TelegramUI/Components/Chat/ChatMessageInteractiveFileNode:ChatMessageInteractiveFileNode', '//submodules/TelegramUI/Components/Chat/ChatMessageInteractiveInstantVideoNode:ChatMessageInteractiveInstantVideoNode', '//submodules/TelegramUI/Components/Chat/ChatMessageLocalTranscription:ChatMessageLocalTranscription', '//submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode:ChatTextInputPanelNode', '//submodules/TelegramUI/Components/LegacyMessageInputPanel:LegacyMessageInputPanel', '//submodules/TelegramUI/Components/PeerInfo/PeerInfoCommon:PeerInfoCommon', '//submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen:PeerInfoScreen', '//submodules/TelegramUI/Components/PeerInfo/ProfileScreen:ProfileScreen', '//submodules/TelegramUI/Components/RichTextAttachmentScreen:RichTextAttachmentScreen', '//submodules/TelegramUI/Components/ShareExtensionContext:ShareExtensionContext', '//submodules/TelegramUI/Components/StorageUsageScreen:StorageUsageScreen', '//submodules/TelegramUI/Components/TextProcessingScreen:TextProcessingScreen', '//submodules/TelegramUI:TelegramUI', '//submodules/TelegramUIPreferences:TelegramUIPreferences', '//submodules/TelegramUniversalVideoContent:TelegramUniversalVideoContent']
targets=manifest['targets']
assert targets and set(targets) == set(allowed) and len(targets) == len(set(targets))
# Importing the module from Swift need not compile the Objective-C archive.
# Ask for its actual library output in this same production invocation.
native_zip = '//third-party/ZipArchive:ZipArchive'
requested = [*targets, native_zip]
# The isolated simulator runner needs the same checked patch and dummy
# configuration but no production outputs, AC/CAS restoration or deployment.
if sys.argv[1:] == ['prepare-simulator']:
    sys.exit(0)
assert len(sys.argv) == 1
start=[str(BAZEL),'--nosystem_rc','--nohome_rc','--output_base='+str(SCRATCH/'output')]
flags=['-c','opt','--ios_minimum_os=15.0','--xcode_version=27.1','--cpu=ios_arm64','--ios_multi_cpus=arm64','--platforms=@build_bazel_apple_support//platforms:ios_arm64','--check_direct_dependencies=off','--define=buildNumber=1','--disk_cache='+os.environ['SETTINGS2_RELEASE_CACHE'],'--remote_cache=','--remote_executor=','--jobs=6','--keep_going']
log=SCRATCH/'execution.zst'
try:
    with (EVIDENCE/'configured.txt').open('w') as f:
        subprocess.run(start+['cquery',*flags,'--output=label','set('+' '.join(requested)+')'],cwd=SOURCE,stdout=f,check=True)
    cmd=start+['build',*flags,'--execution_log_compact_file='+str(log),'--build_event_json_file='+str(SCRATCH/'events.jsonl'),*requested]
    begin=time.monotonic()
    result=subprocess.run(cmd,cwd=SOURCE)
    elapsed=time.monotonic()-begin
    verify()
    rows=[]
    if log.exists():
        rows=read_actions(log)
    write_json(EVIDENCE/'actions.json', rows)
    assert rows and (result.returncode != 0 or all(any(a['target'].lstrip('@')==t and a['mnemonic']=='SwiftCompile' and a['digest'] for a in rows) for t in targets))
    summary=dict(seconds=elapsed,exit=result.returncode,targets=targets,flags=flags,spawns=len(rows),hits=sum(a['cache_hit'] for a in rows),
                 selected=[a for a in rows if a['target'].lstrip('@') in requested],completed=[])
    for line in (SCRATCH/'events.jsonl').open():
        e=json.loads(line)
        name=e.get('id',{}).get('targetCompleted',{}).get('label','').lstrip('@')
        if name in requested and 'completed' in e:
            summary['completed'].append([name,e['completed'].get('success',False)])
    write_json(EVIDENCE/'modules.json',summary)
    print(summary['completed'],flush=True)
    assert result.returncode==0 and set(n for n,ok in summary['completed'] if ok)==set(requested)
finally:
    subprocess.run(start+['shutdown'],cwd=SOURCE,check=False)
