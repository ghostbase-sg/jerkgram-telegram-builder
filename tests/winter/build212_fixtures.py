"""Generate offline Swift tests using current owners. Inputs: source tree and scratch directory."""
from pathlib import Path
import os, sys
source, out = (Path(arg).resolve() for arg in sys.argv[1:])
out.mkdir(parents=True, exist_ok=True)
tests = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(tests))
os.environ['JG_BETA3_SOURCE'] = str(source)
from saved_tags_native import declaration
from test_jg132_beta3_native_tags import NativeTags, OWNERS

fixture = NativeTags()
state = fixture.read(OWNERS[0])
strip = fixture.read('TelegramUI/Sources/ChatSearchTitleAccessoryPanelNode.swift')
history = fixture.read('TelegramUI/Sources/JerkgramSavedTagsController.swift')
gate = '\n'.join(declaration(strip,'struct JerkgramLocalSavedTagsRender'+name+': Equatable {') if name=='Key' else declaration(strip,'struct JerkgramLocalSavedTagsRenderGate {') for name in ['Key','Gate'])
helpers = '\n'.join(declaration(history,'func '+name+'(') for name in ['jerkgramClearingLocalSavedTagsFilter','jerkgramResolveLocalSavedTagsNavigation'])
template = (tests/'fixtures/beta3_native_tags/filter-native.swift').read_text()
(out/'filter.swift').write_text(template.replace('/* EXACT_HISTORY_FILTER */',declaration(state,'    public struct HistoryFilter: Equatable {')).replace('/* EXACT_RENDER_GATE */',gate).replace('/* EXACT_TRANSITION_HELPERS */',helpers))
policy = declaration(fixture.read('Postbox/Sources/LocalSavedTagsTable.swift'),'public enum JerkgramLocalPremiumPolicy {')
(out/'matrix.swift').write_text('import Foundation\n'+policy+'''
struct Peer: Equatable { let id: Int64; func toInt64() -> Int64 { id } }
struct Location { let peerId: Peer?; var threadId: Int64? }
enum Subject { case message, scheduledMessages }
struct State {
    let accountPeerId: Peer
    let chatLocation: Location
    let isPremium: Bool
    var subject: Subject?
''' + declaration(state,'    public var hasLocalSavedTags: Bool {') + '\n' + declaration(state,'    public var usesLocalSavedTagPicker: Bool {') + '''
}
let account = Peer(id: 550974466)
var checks = 0
for premium in [false,true] {
    for local in [false,true] {
        JerkgramLocalPremiumPolicy.update(masterEnabled: local)
        for setting in [false,true] {
            JerkgramLocalPremiumPolicy.updateTags(accountPeerId: account.id, enabled: setting)
            for peer in [account, Peer(id: 509394369)] {
                for thread in [nil, Int64(1)] {
                    for subject: Subject? in [nil,.message,.scheduledMessages] {
                        let state = State(accountPeerId: account, chatLocation: Location(peerId: peer, threadId: thread), isPremium: premium, subject: subject)
                        let allowed = !premium && local && setting && peer == account && thread == nil && subject != .scheduledMessages
                        precondition(state.hasLocalSavedTags == allowed)
                        precondition(state.usesLocalSavedTagPicker == (allowed && !premium))
                        checks += 1
                    }
                }
            }
        }
    }
}
print("PASS premium/local/combined/free policy, account, thread, subject", checks)
''')
(out/'coordinator.swift').write_text(fixture.coordinator_fixture_source())

row = fixture.read('ChatListUI/Sources/Node/ChatListItem.swift')
navigation = fixture.read('Display/Source/Navigation/NavigationContainer.swift')
tracking = navigation.split('let tracksKeyboard = ', 1)[1].split('let navigationTransitionCoordinator', 1)[0].strip()
(out/'surfaces.swift').write_text('''import Foundation
struct UIColor: Equatable {
    let red, green, blue, alpha: CGFloat
    func getRed(_ r: inout CGFloat, green g: inout CGFloat, blue b: inout CGFloat, alpha a: inout CGFloat) -> Bool {
        r = red; g = green; b = blue; a = alpha
        return true
    }
}
enum JerkgramAmbientPlane { static func containsRow(_ active: Bool) -> Bool { active } }
struct Row {
    var view: Bool
    var isNodeLoaded = true
''' + declaration(row,'    private func plateColor(').replace('private func','func') + '''
}
for base in [CGFloat(0),0.15,0.75,1] {
    for pin in [CGFloat(0.10),0.19,0.69,0.93] {
        let color = UIColor(red: pin, green: pin, blue: pin, alpha: 1)
        let under = UIColor(red: base, green: base, blue: base, alpha: 1)
        let plate = Row(view:true).plateColor(color, over:under)
        precondition(plate.alpha < 1 && plate.alpha > 0)
        precondition(abs(plate.red * plate.alpha + base * (1 - plate.alpha) - pin) < 1e-8)
        precondition(Row(view:false).plateColor(color, over:under) == color)
    }
}
struct Controller { let usesSystemKeyboardForInteractivePop, view: Bool }
struct Layout { let inputHeight: CGFloat? }
func viewTreeContainsFirstResponder(view: Bool) -> Bool { view }
for system in [true,false] {
    for first in [true,false] {
        for height: CGFloat? in [nil,0,320] {
            let topController = Controller(usesSystemKeyboardForInteractivePop: system, view: first)
            let layout = Layout(inputHeight: height)
            let tracksKeyboard = ''' + tracking + '''
            precondition(tracksKeyboard == (!system || (first && height == 320)))
        }
    }
}
print("PASS active/inactive pinned backgrounds, 16 colour pairs, 12 keyboard ownership cases")
''')

# Linux-only portability layer for the separately compiled SQLite fixture.
# Work on scratch copies of upstream byte formatting helpers. Keep production
# tag tables, transaction APIs, Core and the page provider unchanged.
from saved_tags_native import verify_fixture
from saved_tags_core_native import assemble_core
import shutil
verify_fixture(tests.parent)
db = out/'sqlite'
db.mkdir(exist_ok=True)
for path in assemble_core(tests.parent,source,db):
    if path.parent != db:
        shutil.copyfile(path, db/path.name)
main = db/'main.swift'
main.write_text(main.read_text()+'\n'+(tests/'fixtures/beta3_native_tags/provider-native.swift').read_text())
for name in ['Coding.swift','ValueBoxKey.swift']:
    p = db/name
    p.write_text(p.read_text().replace('NSMutableString()', 'NSMutableString(capacity: 0)'))
(db/'Linux.swift').write_text('''import Foundation
extension NSMutableString {
    func appendFormat(_ format: String, _ arguments: CVarArg...) {
        self.append(String(format: format, arguments: arguments))
    }
}
''')
hash_root = tests/'fixtures/beta2_bot_codec/official/submodules/MurMurHash32'
header = (hash_root/'PublicHeaders/MurMurHash32/MurMurHash32.h').read_text()
(db/'hash.h').write_text('\n'.join(line for line in header.splitlines() if 'Foundation' not in line and 'NSData' not in line)+'\n')
body = (hash_root/'Sources/MurMurHash32.m').read_text()
(db/'hash.c').write_text(body.replace('#import <MurMurHash32/MurMurHash32.h>', '#include "hash.h"')
                        .replace(declaration(body,'int32_t murMurHash32Data('), ''))
shutil.copyfile('/usr/include/sqlite3.h',db/'sqlite3.h')
(db/'module.modulemap').write_text('module MurMurHash32 { header "hash.h" export * }\nmodule SQLite3 { header "sqlite3.h" export * }\n')
