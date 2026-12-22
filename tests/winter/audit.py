"""Static source contracts. Run at repo root with python3 /path/to/Builder/tests/winter/audit.py."""
from pathlib import Path
import hashlib
import re
import struct
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from native_files_source import verify_source

u = Path("submodules/TelegramUI")
s = Path("submodules/SettingsUI")
asset = (u / "Resources/SGNY.xcassets/SGSnowflake.imageset/SGSnowflake.png").read_bytes()
assert hashlib.sha256(asset).hexdigest() == "60ac39b2635407207d8f5f39e5c6e20139d2854e50af2afba4392ecec7f645a1"
assert struct.unpack(">IIBB", asset[16:26]) == (128, 128, 8, 6)
assert '"//submodules/TelegramUI:TelegramUIResources"' in Path("Telegram/BUILD").read_text()
assert '"Resources/**/*"' in (u / "BUILD").read_text()
w = Path("submodules/WallpaperBackgroundNode")
images = json.loads((u / 'Resources/SGNY.xcassets/SGSnowflake.imageset/Contents.json').read_text())['images']
assert [i for i in images if 'filename' in i] == [dict(filename='SGSnowflake.png', scale='3x', idiom='universal')]
for target in [s, u, w]:
    build = (target / "BUILD").read_text().split("swift_library(", 1)[1].split("\n)", 1)[0]
    assert '"Sources/**/*.swift"' in build
    for source in [*(target / "Sources").rglob("Winter*.swift"), *(target / "Sources").glob("WallpaperNYNode.swift")]:
        for package in source.parents:
            if package == target:
                break
            assert not (package / "BUILD").exists() and not (package / "BUILD.bazel").exists()
        for module in re.findall(r"^import (\w+)$", source.read_text(), re.M):
            if module not in {"Foundation", "UIKit", "ImageIO"}:
                assert re.search(r'/' + module + r'[:"]', build), (target, module)
snow = (w / "Sources/WallpaperNYNode.swift").read_text()
assert snow.count("CAEmitterLayer()") == snow.count("CAEmitterCell()") == 1
for value in ["scale = 0.04", "scaleRange = 0.15", "velocity = 1", "velocityRange = -1.5",
              "xAcceleration = 0.33", "yAcceleration = 1", "emissionRange = .pi",
              "spin = -28.6 * (.pi / 180.0)", "spinRange = 57.2 * (.pi / 180.0)",
              "withAlphaComponent(0.58)", ".circle", ".surface", ".oldestLast",
              "-size.height / 8", "size.width * 1.5"]:
    assert value in snow, value
for term in ["CADisplayLink", "UserDefaults", "MediaBox", "Postbox", "URLSession", "Timer(", "isInFocus", "activeAccountContexts", "historyNodeContainer"]:
    assert term not in snow
node = (u / "Sources/ChatControllerNode.swift").read_text()
assert "winterChat" not in node
assert 'UIImage(bundleImageName: "SGSnowflake")?.cgImage' in snow
assert 'host.addSubnode(node)' in snow and 'self.layer.masksToBounds = true' in snow
assert 'lowPower || reduceMotion ? 3 : 1' in snow and 'cell1.lifetime = 55.0' in snow
owner = (w / 'Sources/WallpaperBackgroundNode.swift').read_text()
assert 'self.winterSnow?.layout(self, size: size)' in owner and 'self.winterSnow?.exit()' in owner
chat = (u / 'Sources/ChatController.swift').read_text()
assert 'WinterSnowDiagnostics.sampleChat' in chat and 'WinterPreferences.shared.changes' in chat and 'snowfall: snowfall' in chat
assert 'WinterSnowDiagnostics.report' in (s / 'Sources/Jerkgram/WinterSettingsController.swift').read_text()

ghost = (s / 'Sources/GhostBase/GhostBaseSettingsController.swift').read_text()
assert ghost.count('pushController?(winterSettingsController(') == 1
assert ghost.count('pushController?(winterDecorationsController(') == 1
assert ghost.count('pushController?(winterDiagnosticsController(') == 1
appearance = ghost.split('if page == .appearance {', 1)[1].split('if page == .about {', 1)[0]
assert 'winterSummaries' not in ghost
for i, route in enumerate(('winter', 'winterProfiles', 'tabs'), 1):
    assert f'.disclosure(1, {i}, GhostBaseSettingsPage.{route}.localizedTitle(strings), "", .{route})' in appearance
assert appearance.index('strings.profileBackground)') < appearance.index('.winter.localizedTitle') < appearance.index('strings.interface)') < appearance.index('strings.backdropDiagnostics)')
assert appearance.count('nil, .winterDiagnostics)') == 1
navigation = (s / 'Sources/Jerkgram/JerkgramNavigationSettings.swift').read_text()
for route, factory in [('tabs', 'jerkgramTabBarController')]:
    assert f'selectedPage == .{route}' in ghost and f'pushController?({factory}(context: context))' in ghost
    assert f'func {factory}(' in navigation
assert 'case "jgTabs":' not in ghost
assert 'isNewsFeedEnabled(appConfiguration:' in navigation and 'JerkgramTabs.visibility(' in navigation
assert re.findall(r'\.init\(\d+, 0, \.toggle\(\.(\w+)', navigation) == ['contacts', 'calls', 'news']
assert 'updateMusicPlaybackSettingsInteractively(' not in navigation and 'playlistControl(' not in navigation
assert 'jerkgramMusicController' not in ghost + navigation and 'selectedPage == .music' not in ghost
assert 'TidePlayerBackgroundMode' not in navigation
assert 'GhostBaseSettingsPage.music' not in ghost and 'case .music:' not in ghost
tide = Path('submodules/JerkgramTide')
player = (tide / 'UI/PlayerScreen.swift').read_text()
assert 'TidePlayerBackgroundMode.allCases' in player and 'TidePlayerBackgroundMode.heading(' in player
assert 'TidePlayerBackgroundMode.current = choice' in player and 'TidePlayerBackgroundMode.changed' in player
assert 'send(.setOrder(' in player and 'send(.setLooping(' in player
assert not (tide / 'UI/MiniPlayer.swift').exists()
preference = Path('submodules/TelegramUIPreferences/Sources/TidePlayerBackgroundMode.swift').read_text()
assert 'case dynamic' in preference and 'case blurredCover' in preference and '?? .dynamic' in preference
for package in (s, tide):
    assert '//submodules/TelegramUIPreferences' in (package / 'BUILD').read_text()
assert 'case "appearance":' in ghost and 'selectedPage == .winter' in ghost
assert 'winter' not in (s / 'Sources/Themes/ThemeSettingsController.swift').read_text().lower()
assert (s / 'Sources/Jerkgram/JerkgramSettingsRootEntries.swift').read_text().count('"appearance"') == 1
peer = u / 'Components/PeerInfo'
for view in ['PeerInfoScreen/Sources/PeerInfoSettingsItems.swift', 'ProfileScreen/Sources/Settings/SettingsRowViews.swift']:
    assert 'jerkgramSettingsRootEntries(' in (peer / view).read_text()
page = (s / 'Sources/Jerkgram/WinterSettingsController.swift').read_text()
assert '.addException' in page and 'makePeerSelectionController(' in page and '.excludeSavedMessages' in page
model = (s / 'Sources/Jerkgram/WinterSettings.swift').read_text()
assert 'Decoration.automatic(Self.rawUser(peer))' in model
assert 'guard Assignment.defaults.contains(others)' in model and 'Decoration.allCases.contains($0)' in model
assert 'Self.canApply(rule, own: own, peer: peer)' in model and 'let localFallback = decoration' in model
assert 'items = WinterSettings.Decoration.allCases' in page and 'items = WinterSettings.Decoration.catalog(' in page
assert 'case .profiles, .personal:' in page and 'WinterAppearanceHeader(' in page
assert 'ThemeSettingsAppIconItem(' in page and 'sample = nil' in page and 'exampleAuthor' not in page
assert 'add(0, 0, .chat(compact)' in page and 'add(2 + Int64(i), 0, .mode(value)' in page
assert all(x not in page for x in ('Анна','Anna','Как у меня','По умолчанию','Случайно для каждого'))
assert 'Flight' in page and '.combined' in page and 'WinterSettings.Area.allCases' in page
ambient = (u / 'Sources/JerkgramAmbientCoordinator.swift').read_text()
plane = (u / 'Images.xcassets/Jerkgram/Settings/AboutPlane.imageset/Plane.svg').read_bytes()
assert plane == Path('Telegram/Telegram-iOS/JerkgramGlassSolid.icon/Assets/Plane.svg').read_bytes()
assert hashlib.sha256(plane).hexdigest() == 'bf53330c359bb661f93b86f292d48206a31027b107e7b92d274c8663d2ceb61a'
assert 'Jerkgram/Settings/AboutPlane' in ambient and 'keyboardLayoutGuide' in ambient
assert 'isUserInteractionEnabled = false' in ambient and 'area == .chats && !external ? Float(0)' in ambient
assert 'settings.snowRate(in: .chats)' in chat
assert page.count('ItemListSwitchItem(') == 2 and 'WinterSettings.Intensity.allCases' in page
assert 'data.strings.jerkgram' in page and 'case let .tab(' not in page
assert '.sectionControl([mineTitle,' in page and 'add(10, 1, .all' not in page
assert 'store.update(.area(area, $0))' in page and 'store.update(.area(area, !selected))' in page
assert 'store.update(.override(account, target, rule, own: own))' in page
assert 'store.update(.override(account, id, WinterSettings.Assignment.none, own: context.account.peerId.toInt64()))' in page
assert 'store.update(.ownerChoice(' in page and 'store.update(.decorationsEnabled($0))' in page
assert 'store.update(.mode(mode))' in page and 'store.update(.others(rule))' in page and 'store.update(.others(.none))' in page
assert 'store.update(.override(account, id, nil))' in page
assert 'items = WinterSettings.Decoration.exceptionCatalog(own: own, peer: id)' in page and 'case let .removeException(' in page
trioView = (peer / 'PeerInfoScreen/Sources/WinterTrioView.swift').read_text()
assert 'choice: settings.resolve(account: account, own: own, peer: peer)' in trioView
assert 'visit.assignment' not in trioView
print('PASS Winter source: exact PNG, Bazel inputs, SGNY emitter, wallpaper ownership, both Settings 2 routes, snow and decorations UI')

model = (s / 'Sources/Jerkgram/WinterSettings.swift').read_text()
flow = (s / 'Sources/Jerkgram/JerkgramArchiveFlowController.swift').read_text()
for token in ['case .effects:', 'case .areas:', 'case .profiles, .personal:', 'case .exceptions:', 'case .diagnostics:', '.sectionControl(', 'case .intensity, .flightIntensity:', 'WinterPreferences.shared.changes', 'updateEffects(settings.example)', '.flightIntensity(level)', 'actions.confirmReset']:
    assert token in page, token
for token in ['case .combined: return 2.8 * flightIntensity.multiplier', 'case .flight: return 10 * flightIntensity.multiplier', 'if recovery?.skipOverrides == true ||', 'decodePortable', 'if c.contains(.areas) || unknownName']:
    assert token in model, token
assert 'settings.winterV1 =' in flow and 'update(.importAccount(' in flow
assert 'WinterPreferences.preview' not in page + ghost + chat + ambient
assert 'host.addSubview(self)' not in ambient and 'field.attach(to: owner.view' not in ambient
for token in ['belowSubview: content', 'field.attach(to: .below(messages)', 'field.attach(to: plane', 'settings.flightRate(in: area)', 'owner.displayNode as? JerkgramAmbientProviding']:
    assert token in ambient, token
assert 'below(historyNodeContainer.view)' in node
for path,anchor in [['submodules/TelegramUI/Sources/ChatControllerNode.swift', 'below(historyNodeContainer.view)'], ['submodules/ChatListUI/Sources/ChatListControllerNode.swift', 'effectiveContainerNode.ambientList'], ['submodules/ItemListUI/Sources/ItemListControllerNode.swift', 'canvas(listNode.view)'], ['submodules/CallListUI/Sources/CallListControllerNode.swift', 'canvas(listNode.view)'], ['submodules/ContactListUI/Sources/ContactsControllerNode.swift', 'canvas(contactListNode.listNode.view)'], ['submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift', 'below(scrollNode.view)'], ['submodules/TelegramUI/Components/News/NewsScreen/Sources/NewsScreenNode.swift', 'canvas(activeList.coreList)'], ['submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/ProfileScreen.swift', 'pageView.map { .below($0.core.pageScroller) }'], ['submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2Screen.swift', 'componentView?.jerkgramListCanvas.map { .canvas($0) }'], ['submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsScreen.swift', '.below($0.core.pageScroller)']]:
    assert anchor in Path(path).read_text(), path
print('PASS Build 215 shared settings, portable v1, R5, native planes and previews')
for source in ['PeerInfoScreen/Sources/PeerInfoScreenPerformButtonAction.swift', 'ProfileScreen/Sources/Actions/ProfileMenuPresenter.swift']:
    assert 'winterDecorationsController(' in (peer/source).read_text()
refs = Path(__file__).resolve().parents[2] / 'patches/settings2-13.5/trio'
index = (refs / 'release.json').read_bytes()
assert hashlib.sha256(index).hexdigest() == 'ad758a7ce270282dc55e3497edf0e45449c4bd6e60307af63b3fed1058f78de6'
expected = {}
for item in json.loads(index)['decorations']:
    prefix = 'JGTrio1-' + item['id'].split('.')[1] + '-'
    expected[prefix + 'Poster.png'] = item['posterSHA256']
    expected.update({prefix + key + '.tgs': clip['tgsSHA256'] for key, clip in item['clips'].items()})
assert len(expected) == 33
assert expected == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (u/'Resources').glob('JGTrio1-*')}
print('PASS frozen Trio source payload')

plane = u / 'Images.xcassets/Jerkgram/Settings/AboutPlane.imageset/Plane.svg'
assert hashlib.sha256(plane.read_bytes()).hexdigest() == 'bf53330c359bb661f93b86f292d48206a31027b107e7b92d274c8663d2ceb61a'
ambient = (u / 'Sources/JerkgramAmbientCoordinator.swift').read_text()
assert 'CAKeyframeAnimation' not in ambient
for token in ['.emitterShape = .circle', '.emitterMode = .surface', '.renderMode = .oldestLast',
              'cell.scale = 0.15', 'cell.scaleRange = 0.25', 'cell.lifetime = 55.0',
              'cell.velocityRange = -1.5', 'cell.birthRate = rate', 'settings.flightRate(in: .chats)',
              'cell.spin = -28.6', 'cell.spinRange = 57.2', 'withAlphaComponent(0.58)']:
    assert token in ambient, token
owner = peer / 'PeerInfoScreen'
assert '"//submodules/LottieBinding:LottieBinding"' in (owner / 'BUILD').read_text()
assert 'instance.renderFrame(with: Int32(sample.index)' in (owner / 'Sources/WinterTrioPlayer.swift').read_text()
assert 'photoCursor.sample(progress, art: art)' in (owner / 'Sources/WinterTrioView.swift').read_text()
print('PASS Flight mask and emitter, Trio photo renderer and direct dependency')

exclusive = (refs / 'resources.json').read_bytes()
assert hashlib.sha256(exclusive).hexdigest() == 'c62fef84aa0c8a4be28b6400dfc8efae6da3e8db0997e44cdd2c73362ef393a6'
expected = {r['bundleName']: r['sha256'] for r in json.loads(exclusive)['runtime']}
assert len(expected) == 44
assert expected == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (u/'Resources').glob('JGEx1-*')}
assert 'decorationsEnabled' in model and 'decorationsEnabled' in page
assert 'ExclusiveArt' not in page
print('PASS exclusive resources, master switch and private catalogue')

verify_source(Path.cwd())
print('PASS Files loader, launch, import, provider, batch and export source fragments')
