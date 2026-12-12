"""Static source contracts. Run at repo root with python3 /path/to/Builder/tests/winter/audit.py."""
from pathlib import Path
import hashlib
import re
import struct

u = Path("submodules/TelegramUI")
s = Path("submodules/SettingsUI")
asset = (u / "Resources/SGSnowflake.png").read_bytes()
assert hashlib.sha256(asset).hexdigest() == "60ac39b2635407207d8f5f39e5c6e20139d2854e50af2afba4392ecec7f645a1"
assert struct.unpack(">IIBB", asset[16:26]) == (128, 128, 8, 6)
assert '"//submodules/TelegramUI:TelegramUIResources"' in Path("Telegram/BUILD").read_text()
assert '"Resources/**/*"' in (u / "BUILD").read_text()
for target in [s, u]:
    build = (target / "BUILD").read_text().split("swift_library(", 1)[1].split("\n)", 1)[0]
    assert '"Sources/**/*.swift"' in build
    for source in (target / "Sources").rglob("Winter*.swift"):
        for package in source.parents:
            if package == target:
                break
            assert not (package / "BUILD").exists() and not (package / "BUILD.bazel").exists()
        for module in re.findall(r"^import (\w+)$", source.read_text(), re.M):
            if module not in {"Foundation", "UIKit", "ImageIO"}:
                assert re.search(r'/' + module + r'[:"]', build), (target, module)
snow = (u / "Sources/WinterChatSnow.swift").read_text()
assert snow.count("CAEmitterLayer()") == snow.count("CAEmitterCell()") == 1
for value in ["scale = 0.04", "scaleRange = 0.15", "velocity = 1", "velocityRange = -1.5",
              "xAcceleration = 0.33", "yAcceleration = 1", "emissionRange = .pi",
              "spin = -28.6 * (.pi / 180)", "spinRange = 57.2 * (.pi / 180)",
              "withAlphaComponent(0.58)", ".circle", ".surface", ".oldestLast",
              "-size.height / 8", "size.width * 1.5"]:
    assert value in snow, value
for term in ["CADisplayLink", "UserDefaults", "MediaBox", "Postbox", "URLSession", "Timer(", "UIImage("]:
    assert term not in snow
node = (u / "Sources/ChatControllerNode.swift").read_text()
for term in ["self.winterMounted, self.isInFocus, self.ownsBackgroundNode", "case .peer = self.chatLocation",
             "self.restrictedNode == nil", "case nil, .message:", "below: self.historyNodeContainer.layer"]:
    assert term in node

ghost = (s / 'Sources/GhostBase/GhostBaseSettingsController.swift').read_text()
assert ghost.count('pushController?(winterSettingsController(') == 1
assert ghost.count('strings.winter, "Chat/Context Menu/ApplyTheme", .winter)') == 1
appearance = ghost.split('if page == .appearance {', 1)[1].split('if page == .about {', 1)[0]
assert appearance.count('.disclosure(1, 8, strings.winter,') == 1
assert 'case "appearance":' in ghost and 'selectedPage == .winter' in ghost
assert 'winter' not in (s / 'Sources/Themes/ThemeSettingsController.swift').read_text().lower()
assert (s / 'Sources/Jerkgram/JerkgramSettingsRootEntries.swift').read_text().count('"appearance"') == 1
peer = u / 'Components/PeerInfo'
for view in ['PeerInfoScreen/Sources/PeerInfoSettingsItems.swift', 'ProfileScreen/Sources/Settings/SettingsRowViews.swift']:
    assert 'jerkgramSettingsRootEntries(' in (peer / view).read_text()
page = (s / 'Sources/Jerkgram/WinterSettingsController.swift').read_text()
assert not re.search(r'flight|decoration|украшени', page, re.I)
assert page.count('ItemListSwitchItem(') == 1 and 'WinterSettings.Intensity.allCases' in page
assert page.count('store.update(') == 2 and 'data.strings.jerkgram' in page
print('PASS Winter source: exact PNG, Bazel inputs, emitter, chat guards, both Settings 2 routes, snow-only UI')
