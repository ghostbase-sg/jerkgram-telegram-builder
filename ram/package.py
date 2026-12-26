"""Validate all embedded executables. Supply ad hoc signing templates for the app and extensions."""
import os
import plistlib
from pathlib import Path
import subprocess as sp

temp = Path(os.environ["RUNNER_TEMP"])
app = temp / "application/Payload/Telegram.app"
host = os.environ["BUNDLE"]
team = "RAMTEST001"
extensions = {"Share", "SiriIntents", "BroadcastUpload", "NotificationContent", "NotificationService", "Widget"}
frameworks = {"TelegramUI", "TelegramCore", "WidgetRuntimeFramework", "Postbox", "MtProtoKit", "SwiftSignalKit"}
assert app.is_dir() and not list(app.rglob("*.mobileprovision"))
assert not list(app.rglob("*.dylib")) or all(p.name.startswith("libswift") for p in app.rglob("*.dylib"))
seen = set()
for folder in [*sorted(app.glob("Frameworks/*.framework")), *sorted(app.glob("PlugIns/*.appex")), app]:
    info = plistlib.loads((folder/"Info.plist").read_bytes())
    identifier = info["CFBundleIdentifier"]
    assert identifier not in seen and (identifier == host if folder == app else identifier.startswith(host+"."))
    seen.add(identifier)
    binary = folder/info["CFBundleExecutable"]
    assert binary.is_file() and not binary.is_symlink()
    assert sp.check_output(["xcrun", "lipo", "-archs", binary], text=True).strip() == "arm64"
    platforms = sp.check_output(["xcrun", "vtool", "-show-build", binary], text=True)
    assert [s.split()[-1] for s in platforms.splitlines() if s.strip().startswith("platform ")] == ["IOS"]
    print(identifier, info["CFBundleShortVersionString"], info["CFBundleVersion"], flush=True)
    if folder.suffix == ".framework":
        assert identifier[len(host)+1:] in frameworks
        sp.run(["codesign", "--force", "--sign", "-", "--timestamp=none", folder], check=True)
        continue
    if folder == app:
        assert info["CFBundleShortVersionString"] == "13.5" and info["CFBundleVersion"] == "1"
        assert info["CFBundleDisplayName"] == "Telegram"
    else:
        assert identifier[len(host)+1:] in extensions
    rights = {
        "application-identifier": team+"."+identifier,
        "com.apple.developer.team-identifier": team,
        "com.apple.security.application-groups": ["group."+host],
        "keychain-access-groups": [team+"."+identifier],
        "get-task-allow": False,
    }
    if folder == app:
        rights["aps-environment"] = "production"
    entitlements = temp/(folder.name+".plist")
    entitlements.write_bytes(plistlib.dumps(rights))
    sp.run(["codesign", "--force", "--sign", "-", "--timestamp=none", "--generate-entitlement-der",
            "--entitlements", entitlements, folder], check=True)
    result = sp.check_output(["codesign", "--display", "--entitlements", ":-", binary])
    assert plistlib.loads(result) == rights
assert seen == {host} | {host+"."+name for name in extensions | frameworks}
sp.run(["codesign", "--verify", "--deep", app], check=True)
