from pathlib import Path
import math,sys,hashlib,gzip,json,re
root=Path(sys.argv[1])/'submodules'
src=(root/'TelegramCore/Sources/PendingMessages/EnqueueMessage.swift').read_text()
fn=src[src.index('private func ghostBaseProtectedSourceMessageLink('):].split('\n}',1)[0]+'\n}'
block=src[src.index('    let direct = source.id.peerId.namespace == Namespaces.Peer.CloudUser'):].split('    let binaryMedia',1)[0]
chat=(root/'TelegramUI/Sources/ChatController.swift').read_text()
idfn=chat[chat.index('    func jerkgramNumericMentionPeerId('):].split('\n    }',1)[0]+'\n    }'
long=(root/'TelegramUI/Sources/Chat/ChatControllerOpenLinkLongTap.swift').read_text()
recognize=long[long.index('        let token: String?'):].split('        if let token,',1)[0]
out=r'''import Foundation
enum Namespaces { enum Peer { static let CloudUser = 0, CloudChannel = 2 } }
struct PeerId:Hashable { let namespace:Int, id:Int64 }
extension Int64 { func _internalGetInt64Value()->Int64 { self } }
struct Id { let peerId:PeerId; let id:Int32 }
struct Peer { let id:PeerId; let name:String; let handle:String? }
struct EnginePeer {
    let debugDisplayTitle:String; let addressName:String?
    init(_ p:Peer) { debugDisplayTitle=p.name; addressName=p.handle }
}
struct Forward { let author:Peer?; let authorSignature:String? }
struct Message { let id:Id; let author:Peer?; let forwardInfo:Forward?; let peers:[PeerId:Peer] }
''' + fn + '''
func project(_ source:Message, _ sourcePeer:Peer?)->(String,String?,PeerId?) {
''' + block + '''
    return (title,attributionLink,mentionPeerId)
}
let me=Peer(id:PeerId(namespace:0,id:1),name:"I",handle:"myself")
let other=Peer(id:PeerId(namespace:0,id:2),name:"Other",handle:nil)
func test(_ author:Peer?,_ forward:Forward?)->(String,String?,PeerId?) {
    project(Message(id:Id(peerId:other.id,id:5),author:author,forwardInfo:forward,peers:[other.id:other]),other)
}
precondition(test(me,nil)==("I","https://t.me/myself",nil))
precondition(test(other,nil)==("Other",nil,other.id))
precondition(test(other,Forward(author:me,authorSignature:nil))==("I","https://t.me/myself",nil))
precondition(test(me,Forward(author:nil,authorSignature:"Anon"))==("Anon",nil,nil))
precondition(test(nil,nil)==("",nil,nil))
print("PASS direct author projection outgoing/incoming/forwarded/anonymous/unknown")
enum Action {case mention(String),url(String),phone(String)}
'''+idfn+'''
func recognizeID(_ action:Action) -> Int64? {
'''+recognize+'''
    return token.flatMap(jerkgramNumericMentionPeerId)
}
for value in [Action.mention("@id123"),.mention("@123"),.url("https://t.me/@id123"),.url("tg://user?id=123")] { precondition(recognizeID(value)==123) }
for value in [Action.phone("123"),.url("https://t.me.evil/@id123"),.url("https://t.me/123"),.url("tg://user?id=123&id=4"),.mention("@id0")] { precondition(recognizeID(value)==nil) }
print("PASS numeric ID input routing, not resolver or UIKit")
'''
Path(sys.argv[2]).write_text(out)
ui=root/'TelegramUI'
art=(ui/'Components/PeerInfo/PeerInfoScreen/Sources/WinterTrioExclusive.swift').read_text()
for f in sorted((ui/'Resources').glob('JGEx1-argent2-*.tgs')):
    data=json.loads(gzip.decompress(f.read_bytes()))
    assert data['layers'] and f'TrioClip(name: "{f.stem}", frames: {int(data["op"]-data["ip"])}, digest: "{hashlib.sha256(f.read_bytes()).hexdigest()}")' in art
assert len(list((ui/'Resources').glob('JGEx1-argent2-*.tgs')))==10
segment=art.split('case .argent2:',1)[1]
values=[float(i) for i in re.findall(r'(?<![A-Za-z])-?\d+(?:\.\d+)?',segment.split('entry:',1)[0])]
side,ax,ay,hx,hy,hw,hh,mx,my,mw,mh=values
assert (hx,hy,hw,hh)==(-70,11,44,44)
assert my<ay
safeY=59
for y in [100,113,130]:
    assert y+(my-ay)*side/512 < safeY <= y+hy
    dx,dy=hx+hw/2,hy+hh/2
    assert abs(math.hypot(dx,dy)-60+2)<5
    assert abs(math.hypot(dx+15,dy)-60+2)>5
print("PASS Argent II 10 clips; 3 synthetic positions lose old envelope gate, retain visible hit and ring exclusion")
from PIL import Image
poster=Image.open(ui/'Resources/JGEx1-argent2-Poster.png').convert('RGBA')
def alpha(x,y):return poster.getpixel((int(ax+x*512/side),int(ay+y*512/side)))[3]
assert alpha(dx,dy)>=128
pixels=[alpha(x,y) for x in range(-70,-26) for y in range(11,55) if abs(math.hypot(x,y)-58)<5]
assert max(pixels)>=128 and min(pixels)<128
print('PASS radius', math.hypot(dx,dy), 'center alpha', alpha(dx,dy), 'overlap opaque',sum(a>=128 for a in pixels),'exposed',sum(a<128 for a in pixels))
