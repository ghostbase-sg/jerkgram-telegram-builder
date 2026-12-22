"""Swift host checks for the exact tab reducer, preference keys, shared background storage and localized failures."""
import os,sys,subprocess,tempfile
from pathlib import Path
src=Path(sys.argv[1]).resolve()/'submodules'
work=Path(tempfile.mkdtemp(dir=os.environ['TMPDIR']))
settings=src/'SettingsUI/Sources'
ghost=(settings/'GhostBase/GhostBaseSettingsController.swift').read_text()
nav=(settings/'Jerkgram/JerkgramNavigationSettings.swift').read_text()
mode=src/'TelegramUIPreferences/Sources/TidePlayerBackgroundMode.swift'
issue=(src/'PresentationDataUtils/Sources/AlertTheme.swift').read_text()
def declaration(s,key):
 i=s.index(key);return s[i:s.index('\n}',i)+2]
s='import Foundation\n'+declaration(ghost,'public enum JerkgramTabs')+'\n'+declaration(nav,'extension JerkgramTabs')+'\n'
s+=declaration(issue,'private func retainedHistoryFailure')+'\n'
assert 'tideBackgroundChanges' not in nav and 'jerkgramMusicController' not in nav+ghost
player=(src/'JerkgramTide/UI/PlayerScreen.swift').read_text()
assert 'TidePlayerBackgroundMode.current = choice' in player and 'TidePlayerBackgroundMode.changed' in player
s+=r'''
typealias T=JerkgramTabs
typealias Mode=TidePlayerBackgroundMode
let account:Int64 = -92200
let other:Int64 = 123456
let store=UserDefaults.standard
let allKeys=["contacts","hideContacts","hideCalls","hideNews"]
if CommandLine.arguments.last=="reopen" {
    precondition(T.options(account)==["otherOption","hideContacts","hideNews"])
    precondition(T.options(other)==["contacts","legacy"])
    precondition(Mode.current == .blurredCover)
    precondition(store.string(forKey:"music-playback-sentinel")=="keep")
    print("PASS fresh-process tabs, signed account keys, foreign values and device-wide background")
    exit(0)
}
class Recorder {var count=0}
let hits=Recorder()
let token=NotificationCenter.default.addObserver(forName: T.changed,object:nil,queue:nil){notification in
    precondition(notification.object as? Int64 == account)
    hits.count+=1
}
store.set(["contacts","legacy"],forKey:T.key(other))
var n=0
for mask in 0..<16 {
    var keys=Set(["otherOption"])
    for (i,key) in allKeys.enumerated() where mask & (1<<i) != 0 {keys.insert(key)}
    store.set(keys.sorted(),forKey:T.key(account))
    let previous=T.visibility(account,calls:true,news:true)
    precondition(previous.contacts == (keys.contains("contacts") || (!previous.news && !keys.contains("hideContacts"))))
    precondition(T.options(account)==keys)
    T.update(.showNews(!previous.news,contacts:previous.contacts),account:account)
    let now=T.visibility(account,calls:true,news:true)
    precondition(now.contacts==previous.contacts && now.calls==previous.calls && now.news != previous.news)
    for contacts in [false,true] {
        store.set(keys.sorted(),forKey:T.key(account))
        let count=hits.count
        T.update(.showContacts(contacts),account:account)
        let updated=T.options(account)
        precondition(updated.contains("contacts")==contacts && updated.contains("otherOption"))
        precondition(updated.contains("hideContacts") != contacts)
        T.update(.showContacts(contacts),account:account)
        precondition(hits.count==count+(keys==updated ? 0:1))
        for showCalls in [false,true] {
            for showNews in [false,true] {
                T.update(.showCalls(showCalls),account:account)
                T.update(.showNews(showNews,contacts:contacts),account:account)
                for canCall in [false,true] {
                    for canNews in [false,true] {
                        let tabs=T.visibility(account,calls:canCall,news:canNews)
                        precondition(tabs.calls==(showCalls && canCall) && tabs.news==(showNews && canNews))
                        precondition(tabs.contacts==contacts)
                        n+=1
                    }
                }
            }
        }
        precondition(T.options(other)==["contacts","legacy"])
    }
}
T.update(.showContacts(false),account:account)
T.update(.showCalls(true),account:account)
T.update(.showNews(false,contacts:false),account:account)
NotificationCenter.default.removeObserver(token)
print("PASS", n, "tab combinations, all 16 legacy masks, independent Contacts / News, eligibility and isolation")
store.set("keep",forKey:"music-playback-sentinel")
precondition(Mode.allCases == [.dynamic, .blurredCover])
precondition(Mode.current == .dynamic)
var events=[Mode.current]
let observation=NotificationCenter.default.addObserver(forName:Mode.changed,object:nil,queue:nil){_ in events.append(.current)}
for _ in 0..<150 {
    Mode.current = .blurredCover
    Mode.current = .blurredCover
    Mode.current = .dynamic
}
precondition(events.count == 301 && events.last == .dynamic)
NotificationCenter.default.removeObserver(observation)
Mode.current = .blurredCover
precondition(events.count == 301 && store.synchronize())
print("PASS shared Tide notifications, 150 mode cycles, duplicate choice, disposal and final persistence")
for phase in ["CONTENT-TTL","CONTENT-PROTECTED","SNAPSHOT-PAYLOAD","RECHECK-COUNT","MEDIA","BUSY","PAGE","VERIFY-EPHEMERAL","CONTENT-UNSUPPORTED","CONTENT-REPLY-TIMER"]{
    let ru=retainedHistoryFailure(phase,ru:true),en=retainedHistoryFailure(phase,ru:false)
    precondition(ru != en && ru.contains(phase) && en.contains(phase))
}
print("PASS RU/EN retention failures")
'''
(work/'main.swift').write_text(s)
kit=src/'SSignalKit/SwiftSignalKit/Source'
subprocess.run(['swiftc','-swift-version','5','main.swift',mode,*(kit/(name+'.swift') for name in ['Atomic','Disposable','Subscriber','Signal','Signal_Take']),'-o','testSettings217'],cwd=work,check=True)
env=dict(os.environ,HOME=str(work),XDG_CONFIG_HOME=str(work/'preferences'),XDG_CACHE_HOME=str(work/'cache'))
for arg in ('initial','reopen'):subprocess.run(['./testSettings217',arg],cwd=work,check=True,env=env)
