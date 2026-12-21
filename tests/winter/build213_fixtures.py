# Reuse the exact Build 212 harness, SQLite and Postbox boundary.
from pathlib import Path
import runpy
env = runpy.run_path(str(Path(__file__).with_name('build212_fixtures.py')))
source,out,db,decl=(env[k] for k in ('source','out','db','declaration'))
def read(p): return (source/'submodules'/p).read_text()
model=read('SettingsUI/Sources/Jerkgram/WinterSettings.swift')
stage=decl(read('JerkgramCore/Sources/JerkgramArchiveContinuity.swift'),'public enum JerkgramArchiveContinuityError: Error {')+'\n'+decl(read('JerkgramCore/Sources/JerkgramArchiveContinuity.swift'),'public enum JerkgramArchiveStaging {')
leases=decl(read('JerkgramCore/Sources/JerkgramStore.swift'),'public enum JerkgramLocalStorageOperations {')
tabs=decl(read('SettingsUI/Sources/GhostBase/GhostBaseSettingsController.swift'),'public enum JerkgramTabs {')
(out/'owners.swift').write_text('\n'.join([model,stage,leases,tabs])+r'''
let pixi:Int64 = 550974466
let anat:Int64 = 509394369
let dev:Int64 = (8709195199 & 0xffffffff) | (2 << 35)
typealias D = WinterSettings.Decoration
precondition(WinterSettings.rawUser(dev) == 8709195199)
precondition(D.catalog(1).count == 3 && D.catalog(pixi).count == 8)
precondition(D.catalog(anat).last == .kasumi && D.catalog(WinterSettings.rawUser(dev)).last == .argent2)
var state = WinterSettings()
precondition(state.ownerChoice(account: 1, own: pixi) == .pair)
state.apply(.ownerChoice(1,pixi,.argent2))
state.apply(.ownerChoice(2,anat,.frost))
state.apply(.ownerChoice(2,anat,.cross))
state.apply(.ownerChoice(3,dev,nil))
let clone = try JSONDecoder().decode(WinterSettings.self,from: JSONEncoder().encode(state))
precondition(clone.ownerChoice(account: 1,own: pixi) == .argent2)
precondition(clone.ownerChoice(account: 2,own: anat) == .frost)
precondition(clone.ownerChoice(account: 3,own: dev) == .argent2)
let portable = try WinterSettings.decodePortable(JSONEncoder().encode(state.portable(account: 1)))
state.apply(.importAccount(4,portable))
precondition(state.ownerChoice(account:4,own:pixi) == .argent2 && state.ownerChoice(account:4,own:123) == nil)
print("PASS catalog, packed 64-bit user, isolation, explicit choice, authorization, portable rebasing")
let defaults = UserDefaults.standard
var raw = try JSONSerialization.jsonObject(with: JSONEncoder().encode(state)) as! [String:Any]
for bad in [42, NSNull(), ["bad"], ["key":true], "future"] as [Any] {
    raw["ownerChoices"] = ["1":"wired","2":"pole","3":bad] as [String:Any]
    let original = try JSONSerialization.data(withJSONObject:raw)
    defaults.set(original,forKey:WinterSettings.key)
    let recovered = WinterSettings.load(from:defaults)
    precondition(recovered.original as? Data == original)
    var copy = recovered.value
    precondition(copy.ownerChoice(account:1,own:pixi) == .wired && copy.ownerChoice(account:2,own:anat) == .pole)
    precondition(copy.profileState(account:1,own:pixi,peer:12).resolve(account:1,own:pixi,peer:12) == .wired)
    copy.apply(.flight(true))
    defaults.set(try JSONEncoder().encode(copy),forKey:WinterSettings.key)
    precondition(WinterSettings.load(from:defaults).value.ownerChoice(account:1,own:pixi) == .wired)
}
print("PASS mixed owner recovery, preserved original, editor projection and reload")
let tmp = FileManager.default.temporaryDirectory
for prefix in ["jerkgram-export-","jerkgram-import-"] {
  let path = tmp.appendingPathComponent(prefix+UUID().uuidString,isDirectory:true)
  precondition(JerkgramArchiveStaging.register(path,temporaryRoot:tmp))
  precondition(!JerkgramArchiveStaging.register(path,temporaryRoot:tmp))
  JerkgramArchiveStaging.release(path)
  precondition(JerkgramArchiveStaging.register(path,temporaryRoot:tmp))
  JerkgramArchiveStaging.release(path)
  precondition(!JerkgramArchiveStaging.register(path,temporaryRoot:path))
}
for encrypted in [true,false] {
 let dir = JerkgramArchiveStaging.reserve(export:true)
 precondition(!JerkgramArchiveStaging.register(dir,temporaryRoot:tmp))
 try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:false)
 let file = dir.appendingPathComponent(encrypted ? "encrypted" : "plain")
 try Data([1,2,3]).write(to:file)
 _ = try JerkgramArchiveStaging.sweepOrphans(temporaryRoot:tmp,now:Date.distantFuture)
 precondition(FileManager.default.fileExists(atPath:file.path))
 JerkgramArchiveStaging.release(dir)
 try FileManager.default.removeItem(at:dir)
}
print("PASS 214 owned staging reservation, create/write, active sweep exclusion, release in both branches")
let lease = JerkgramLocalStorageOperations.begin(accountPeerId:1)!
precondition(JerkgramLocalStorageOperations.begin(accountPeerId:1) == nil)
JerkgramLocalStorageOperations.end(accountPeerId:1,lease:lease)
precondition(JerkgramLocalStorageOperations.begin(accountPeerId:1) != nil)
print("PASS staging roots, lease contention, release, re-entry")
for mask in 0..<16 {
 let options = ["contacts","hideContacts","hideCalls","hideNews"].enumerated().compactMap { mask & (1 << $0.offset) != 0 ? $0.element : nil }
 UserDefaults.standard.set(options,forKey:JerkgramTabs.key(18))
 for feed in [false,true] {
  for calls in [false,true] {
   let v = JerkgramTabs.visibility(18,calls:calls,news:feed)
   precondition(v.calls == (calls && mask & 4 == 0) && v.news == (feed && mask & 8 == 0))
   precondition(v.contacts == (mask & 1 != 0 || (!v.news && mask & 2 == 0)))
  }
 }
}
precondition(JerkgramTabs.options(19).isEmpty)
print("PASS 64 optional tab cases")
''')
swift=read('TelegramCore/Sources/TelegramEngine/Messages/LocalSavedTagsService.swift')
mutate=decl(swift,'    public func assignEmoji(')+'\n'+decl(swift,'    public func migrateReaction(')
core=db/'Core.swift'
core.write_text(core.read_text()+'''
final class ReactionFixture {
    let tx: Transaction
    let selfPeerId: PeerId
    init(_ tx: Transaction, _ id: PeerId) { self.tx=tx; self.selfPeerId=id }
    func transaction<T>(_ body: @escaping (Transaction)->Result<T,LocalSavedTagsError>) -> Signal<Result<T,LocalSavedTagsError>,NoError> {
        Signal { sink in sink.putNext(body(self.tx)); sink.putCompletion(); return EmptyDisposable }
    }
'''+mutate+'\n}\n')
main=db/'main.swift'
main.write_text(main.read_text().replace('    print("PASS fresh-process SQLite reopen")','''
    let (_, reopenedEmoji) = open("emoji.sqlite")
    let persisted = try reopenedEmoji.catalogue(selfPeerId: peer)
    require(persisted.tags.count == 1 && persisted.tags.first?.name == "❤️ Loved" && persisted.totalMembershipCount == 2, "reaction reopen")
    print("PASS fresh-process SQLite reopen, renamed reactions")''')+'''
let (emojiBox, _) = open("emoji.sqlite")
let etx = Transaction(FixturePostbox(emojiBox))
etx.fixtureState = AuthorizedAccountState(peerId: peer)
let fixtureEmoji = ReactionFixture(etx, peer)
let selectedIds = [message(1).id,message(2).id]
for id in selectedIds { etx.fixtureMessages[id] = Message(id:id,timestamp:123,threadId:nil) }
func assign(_ symbol: String, _ selected: [MessageId], _ toggle: Bool, stale: Bool = false, tagId: String? = nil) throws {
    var result: Result<Int64,LocalSavedTagsError>?
    let _ = fixtureEmoji.assignEmoji(symbol,messageIds:selected,toggle:toggle,generation:JerkgramLocalPremiumPolicy.generation &+ (stale ? 1:0), tagId: tagId).start(next: { result=$0 })
    _ = try result!.get()
}
emojiBox.begin()
let empty214 = try etx.localSavedTagsCatalogue(selfPeerId:peer).get()
require(empty214.tags.isEmpty,"start with empty catalogue")
try assign("❤️",[selectedIds[0]],false)
let first214 = try etx.localSavedTagsCatalogue(selfPeerId:peer).get()
require(first214.tags.count == 1 && first214.totalMembershipCount == 1 && first214.revision == empty214.revision + 1,"single first publication")
print("PASS 214 first tag single revision, no prior definition")
try assign("❤️",selectedIds,false)
try assign("❤️",selectedIds,false)
try assign("👍",selectedIds,true)
let both = try etx.localSavedTagsCatalogue(selfPeerId:peer).get()
require(both.totalMembershipCount == 4,"multi-tag batch/idempotence")
let heart = both.tags.first { $0.name == "❤️" }!
_ = try etx.renameLocalSavedTag(selfPeerId:peer,tagId:heart.id,name:"❤️ Loved").get()
try assign("❤️",selectedIds,true)
try assign("❤️",selectedIds,true)
try assign("👍",selectedIds,true)
_ = try etx.deleteLocalSavedTag(selfPeerId:peer,tagId:both.tags.first { $0.name == "👍" }!.id).get()
rejects(.invalidMessage) { try assign("⭐",selectedIds,true,stale:true) }
rejects(.unavailable) { try assign("⭐",[message(300).id],true) }
let second = try etx.createLocalSavedTag(selfPeerId:peer,name:"❤️ Urgent").get()
rejects(.duplicateName) { try assign("❤️",selectedIds,false) }
rejects(.duplicateName) { try assign("❤️",selectedIds,false,tagId:second.id) }
_ = try _internal_setLocalSavedTag(transaction:etx,selfPeerId:peer,tagId:second.id,messageIds:selectedIds,assigned:true,creating:nil).get()
rejects(.duplicateName) { try assign("❤️",selectedIds,true) }
func migrate(_ symbol:String) throws {
    var result: Result<Int64,LocalSavedTagsError>?
    let _ = fixtureEmoji.migrateReaction(tagId:second.id,expectedName:"❤️ Urgent",to:symbol,generation:JerkgramLocalPremiumPolicy.generation).start(next: {result=$0})
    _ = try result!.get()
}
rejects(.duplicateName) { try migrate("❤️") }
rejects(.duplicateName) { try migrate("❤") }
try migrate("🔥")
rejects(.unavailable) { try migrate("👍") }
let resultTags = try etx.localSavedTagsCatalogue(selfPeerId:peer).get()
require(resultTags.tags.first{$0.id==second.id}?.count==2 && resultTags.tags.first{$0.id==heart.id}?.count==2 && resultTags.tags.first{$0.id==second.id}?.name=="🔥 Urgent","215 preserved memberships and identity")
try assign("🔥",selectedIds,true)
try assign("❤️",selectedIds,true)
print("PASS 215 migration, conflicting and stale choices, independent reactions")
try assign("❤️",selectedIds,false,tagId:heart.id)
_ = try etx.deleteLocalSavedTag(selfPeerId:peer,tagId:second.id).get()
rejects(.tagNotFound) { try assign("❤️",selectedIds,false,tagId:second.id) }
print("PASS ambiguous emoji rejected, UUID rename/assign/remove and deleted UUID")
emojiBox.commit()
print("PASS exact assignEmoji, multi-tag, rename, delete, stale generation and absent IDs")
''')

# Execute the actual writer with small typed Telegram model stand-ins. Exercise
# its on-disk framing directly. SSZipArchive/MediaBox/RPC require Apple tests.
writer=read('TelegramUI/Sources/JGChatExport.swift').split('private final class JGConversationWriter {',1)[1]
writer=writer[:writer.index('    var requests: ')] + writer[writer.index('    func append('):]
writer=writer[:writer.index('        let zip = root.')]+'        return file\n    }\n}\n'
(out/'writer.swift').write_text(r'''import Foundation
struct PeerId: Equatable { let id: Int64; func toInt64() -> Int64 { id } }
struct Peer { let id: PeerId; let title: String }
struct EnginePeer { let compactDisplayTitle: String; init(_ p: Peer) { compactDisplayTitle=p.title } }
struct PeerBox {
    var account: Self { self }; var postbox: Self { self }; var mediaBox: Self { self }
    func completedResourcePath(_ resource: MediaResource) -> String? { resource.path }
}
typealias AccountContext=PeerBox
typealias MediaResourceId=String?
struct MediaResource { var path: String?; var id: String? { path } }
enum MediaBoxContent {
    static func export(path: String, to: String) -> Bool {
        do { try FileManager.default.copyItem(atPath:path,toPath:to); return true } catch { return false }
    }
}
struct TelegramMediaFile {
    let resource: MediaResource
    var fileName: String? = nil
    var isVideo=false, isVoice=false, isInstantVideo=false, isMusic=false
}
struct TelegramMediaImage { struct Rep { let resource: MediaResource }; let representations: [Rep] }
struct TelegramMediaAction {}
struct TelegramMediaExpiredContent {}
struct EphemeralMessageAttribute {}
struct AutoremoveTimeoutMessageAttribute {}
struct AutoclearTimeoutMessageAttribute {}
struct ReplyMessageAttribute { let messageId: ID }
struct ID { let peerId: PeerId; let id: Int32 }
struct Forward { let author: Peer?; let authorSignature: String? }
struct Message {
    let id: ID; let timestamp: Int32; var author: Peer?
    var text="<script>alert(1)</script>&"
    var media: [Any]=[]; var attributes: [Any]=[]
    var groupingKey: Int64?; var threadId: Int64?; var forwardInfo: Forward?
    var containsSecretMedia=false; var protect=false
    var restrictedContentAttribute: Int? = nil
    func isCopyProtected()->Bool { protect }
}
final class JGConversationWriter {
'''+writer+r'''
let p = PeerId(id:7)
func row(_ n: Int32) -> Message { Message(id:ID(peerId:p,id:n),timestamp:n,author:Peer(id:p,title:"Alice & Bob")) }
for html in [false,true] {
    let writer=JGConversationWriter(context:PeerBox(),peer:p,name:"<chat>",lower:2,upper:9,html:html,selection:[true,true,true,true])
    var middle=row(5)
    middle.attributes=[ReplyMessageAttribute(messageId:row(2).id)]
    middle.media=[TelegramMediaFile(resource:MediaResource(path:nil),fileName:"../evil<script>")]
    var protected=row(6); protected.protect=true
    var expired=row(7); expired.attributes=[AutoclearTimeoutMessageAttribute()]
    var local=row(8); local.media=[TelegramMediaFile(resource:MediaResource(path:"/etc/hostname"),fileName:"../../test.txt")]
    local.media.append(TelegramMediaImage(representations:[.init(resource:MediaResource(path:"/etc/hostname")), .init(resource:MediaResource(path:nil))]))
    try writer.append([row(9),local,expired])
    try writer.append([protected])
    try writer.append([middle,row(2),row(1)])
    writer.download=true
    writer.failures[nil]="Истекло время загрузки"
    let output=try writer.finish()
    precondition(writer.report.contains("Истекло время загрузки") && writer.reducedCount == 1)
    let content=try Data(contentsOf: output)
    precondition(String(decoding:content,as:UTF8.self).contains(html ? "Уменьшенная копия" : "reduced"))
    precondition(writer.count==3 && writer.skipped==2 && writer.missing==1)
    precondition(FileManager.default.fileExists(atPath:output.deletingLastPathComponent().appendingPathComponent("media/8_0.bin").path))
    if html {
        let s=String(decoding:content,as:UTF8.self)
        precondition(!s.contains("<script>") && s.contains("&lt;script&gt;") && s.contains("href=\"#message2\""))
    } else {
        let json=try JSONSerialization.jsonObject(with:content) as! [String:Any]
        let messages=json["messages"] as! [[String:Any]]
        precondition(messages.map{$0["id"] as! Int} == [2,5,8] && messages[1]["reply_to_message_id"] as! Int == 2)
    }
    writer.cancelled.cancel()
    do { try writer.append([row(3)]); fatalError() } catch {}
}
print("PASS HTML escaping, JSON chronology, date range, replies, missing media, protected rows, path safety and cancellation")
''')

search=read('TelegramUI/Sources/ChatControllerUpdateSearch.swift')
# Execute production updateSearch through the native engine call, replacing only
# network/results delivery. The earlier guard-only fixture missed a dropped paste.
pre=search[search.index('    func updateSearch('):search.index('                        |> delay(')]
tail=search[search.rindex('        return '):search.rindex('\n}')]
(out/'filter214.swift').write_text(r'''import Foundation
struct Peer:Equatable {let id:Int}
enum Domain:Equatable { case everything, tag(String), member(Peer), members }
struct Search { var domain:Domain; var query:String; var resultsState:ChatSearchResultsState?=nil
 func withUpdatedResultsState(_ s:ChatSearchResultsState?) -> Self {var v=self;v.resultsState=s;return v}
}
struct Filter { var localSavedTagId:String?; var customTag:String?=nil }
struct ChatPresentationInterfaceState {
 var search:Search?
 var historyFilter:Filter?
 func updatedHistoryFilter(_ f:Filter?) -> Self {var v=self;v.historyFilter=f;return v}
 func updatedDisplayHistoryFilterAsList(_ value:Bool)->Self {self}
 func updatedSearch(_ s:Search) -> Self {var v=self;v.search=s;return v}
}
typealias SearchMessagesState=Int
struct ChatSearchResultsState {let currentId:Int?;let messageIndices:[Peer];let state:Int}
enum MessageReaction {typealias Reaction=String}
enum ReactionsMessageAttribute {static func reactionFromMessageTag(tag:String)->String? {tag}}
enum Location:Equatable {
 case peer(peerId:Int,fromId:Int?,tags:Int?,reactions:[String]?,threadId:Int64?,minDate:Int?,maxDate:Int?)
}
enum ChatLocation {
 struct Thread {let threadId:Int64}
 case peer,replyThread(Thread),customChatContents
 var peerId:Int? {1}
}
struct ChatSearchState:Equatable {let query:String;let location:Location;let loadMoreState:Int?}
class Stub {func set<T>(_ v:T){}}
class MetaDisposable {func set(_ v:Int?){}}
enum ResultValue {case single(Int?)}
struct ResultStub {func set(_ v:ResultValue){}}
class Owner {
 let chatLocation=ChatLocation.peer
 var searchState:ChatSearchState?
 let searching=Stub(), searchResultsCount=Stub(),searchResult=ResultStub()
 var searchDisposable:MetaDisposable?
 var context:Owner {self};var engine:Owner {self};var messages:Owner {self}
 var calls=[String]()
 func searchMessages(location:Location,query:String,state:Int?,limit:Int32)->Bool {
    calls.append(query);return true
 }
''' + pre + '''
                        precondition(search)
                        _ = searchDisposable
                    }
                }
            }
        }
''' + tail + '''
}
let owner=Owner()
for query in ["a","вставлено целиком","📎","a"] {
 let input=ChatPresentationInterfaceState(search:Search(domain:.everything,query:""),historyFilter:Filter(localSavedTagId:"id"))
 let n=owner.calls.count
 precondition((owner.updateSearch(input) ?? input).historyFilter != nil && owner.calls.count == n)
 let paste=input.updatedSearch(Search(domain:.everything,query:query))
 let after=owner.updateSearch(paste) ?? paste
 print("first event",query,"filter",after.historyFilter as Any,"engine calls",owner.calls.count-n)
 precondition(after.historyFilter == nil && owner.calls.count==n+1 && owner.calls.last==query)
 _=owner.updateSearch(after)
 precondition(owner.calls.count==n+1)
}
let member=ChatPresentationInterfaceState(search:Search(domain:.member(Peer(id:3)),query:"me"),historyFilter:Filter(localSavedTagId:"id"))
let after=owner.updateSearch(member) ?? member
precondition(after.historyFilter==nil && owner.calls.last=="me")
print("PASS 214 R1 first event engine invocation, paste, empty strip, member domain and duplicate suppression")
''')
picker=read('LegacyMediaPickerUI/Sources/LegacyMediaPickers.swift')
square=picker.split('if round, let source = initialAdjustments {',1)[1].split('adjustments = TGVideoEditAdjustments(',1)[0].replace('source.cropRect','source')
trim=picker.split('trimEndValue: min(source.trimEndValue, ',1)[1].split('), toolValues:',1)[0]
(out/'round214.swift').write_text('''import Foundation
for source in [CGRect(x:0,y:0,width:1920,height:1080), CGRect(x:39,y:17,width:720,height:1280), CGRect(x:1,y:2,width:500,height:500)] {
'''+square+'''
 precondition(square.width == square.height && square.midX == source.midX && square.midY == source.midY && source.contains(square))
}
for source in [(trimStartValue:7.0,trimEndValue:85.0),(trimStartValue:21.0,trimEndValue:24.0)] {
 let end = min(source.trimEndValue, ''' + trim + ''')
 precondition(end == (source.trimEndValue > 80 ? 67 : 24))
}
print("PASS 214 center crop landscape portrait inset square and trim limits")
''')

prepare=decl(read('TelegramUI/Sources/JGChatExport.swift'),'    private func prepare(')
(out/'scheduler.swift').write_text(r'''import Foundation
infix operator |>: AdditionPrecedence
func |> (s: Transfer, f:(Transfer)->Transfer)->Transfer { f(s) }
func take(_ n:Int)->(Transfer)->Transfer { { $0 } }
func deliverOnMainQueue(_ s:Transfer)->Transfer { s }
class ActionDisposable {
 let cancel:()->Void
 init(_ f:@escaping ()->Void){cancel=f}
}
class DisposableSet {
 var d:[ActionDisposable]=[]
 func add(_ x:ActionDisposable){d.append(x)}
 func dispose(){let old=d; d=[];old.forEach{$0.cancel()}}
 func set(_ x:DisposableSet){add(ActionDisposable{x.dispose()})}
}
var active=0, peak=0
struct Transfer {
 let index:Int
 func start(next:@escaping (String)->Void)->ActionDisposable {
  active+=1;peak=max(peak,active)
  let work=DispatchWorkItem{active-=1;next(self.index==7 ? "timeout":"")}
  DispatchQueue.main.asyncAfter(deadline:.now()+Double(4-index%4)*0.001,execute:work)
  return ActionDisposable{work.cancel()}
 }
}
class JGConversationWriter {
 let cancelled=Progress(totalUnitCount:1)
 let requests=(0..<70).map{($0,Transfer(index:$0))}
 let plans=[Int]()
 var failures=[Int:String]()
 func mark(_ title:String){}
}
class Owner {
 let task=DisposableSet()
 var canExportConversation=true
 var available: Bool { canExportConversation }
 var owner:Owner? {self}
 var status:Owner {self}
 var text=""
 let ru = true
 var downloadSamples: [Int] = []
 func showDownload(_ completed:Int,total:Int) {
  precondition(total == 70 && completed >= (downloadSamples.last ?? 0) && completed < total)
  downloadSamples.append(completed)
 }
 func fail(){fatalError()}
 func run(){prepare(JGConversationWriter())}
 func write(_ job:JGConversationWriter) {
  precondition(active==0 && peak==3 && job.failures==[7:"timeout"])
  precondition(Set(downloadSamples)==Set(0..<70))
  print("PASS 214 scheduler 70 transfers, out-of-order callbacks, limit 3, single timeout")
  exit(0)
 }
'''+prepare+'''
}
let owner=Owner()
owner.run()
DispatchQueue.main.asyncAfter(deadline:.now()+5){fatalError()}
dispatchMain()
''')
