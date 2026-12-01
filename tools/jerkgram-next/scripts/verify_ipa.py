"""Verify signed entitlement payloads and dylib load commands against Build 183."""
import json
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

import jerkgram_finalize_build126_keychain_package1 as macho
import jerkgram_finalize_build128_file_picker_package1 as picker
from package_jg13 import ROOT, EXTENSIONS, require, sha256_file, verify


COMPATIBILITY_ASSETS = (macho.ASSET, picker.FILE_PICKER_ASSET)


def verify_compatibility_payload(frameworks, scratch):
    for asset in COMPATIBILITY_ASSETS:
        approved = scratch / ("approved-" + asset.name)
        packaged = scratch / ("packaged-" + asset.name)
        shutil.copyfile(asset, approved)
        shutil.copyfile(frameworks / asset.name, packaged)
        subprocess.run(["codesign", "--remove-signature", str(approved), str(packaged)], check=True)
        require(sha256_file(approved) == sha256_file(packaged), "Compatibility dylib changed beyond signing: " + asset.name)


def preflight_signing():
    with tempfile.TemporaryDirectory(prefix="jg13-signing-") as tmp:
        root = Path(tmp)
        for asset in COMPATIBILITY_ASSETS:
            copy = root / asset.name
            shutil.copyfile(asset, copy)
            subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", str(copy)], check=True)
            subprocess.run(["codesign", "--verify", "--strict", "--all-architectures", str(copy)], check=True)
        verify_compatibility_payload(root, root)
    print("Sideload dylib signing and payload integrity verified")


def signed_entitlements(binary):
    for start, size in macho._slice_starts(binary):
        commands, _, _ = macho._thin_load_commands(binary, start, size)
        signature, = (offset for command, offset, _ in commands if command == 0x1D)
        signature_offset, signature_size = struct.unpack_from("<II", binary, signature + 8)
        require(signature_offset + signature_size <= size, "Signature exceeds Mach-O slice")
        data = binary[start + signature_offset:start + signature_offset + signature_size]
        magic, length, count = struct.unpack_from(">III", data)
        require(magic == 0xFADE0CC0 and 12 + count * 8 <= length <= len(data), "Invalid signature container")
        entries = (struct.unpack_from(">II", data, offset) for offset in range(12, 12 + count * 8, 8))
        location, = (offset for slot, offset in entries if slot == 5)
        magic, size = struct.unpack_from(">II", data, location)
        require(magic == 0xFADE7171 and location + size <= length, "Invalid entitlement slot")
        yield plistlib.loads(data[location + 8:location + size])


def main(ipa):
    config = json.loads((ROOT / "jerkgram-migration.json").read_text())
    verify(ipa, config)
    bundle_id = config["bundle_id"]
    team = "C67CF9S4VU"
    with zipfile.ZipFile(ipa) as archive:
        require(archive.testzip() is None, "IPA archive checksum failed")
        main_plist, = (name for name in archive.namelist()
                       if name.startswith("Payload/") and name.endswith(".app/Info.plist") and name.count("/") == 2)
        root = main_plist.removesuffix("Info.plist")
        for extension in [None, *EXTENSIONS]:
            bundle = root if extension is None else root + "PlugIns/" + extension + "/"
            info = plistlib.loads(archive.read(bundle + "Info.plist"))
            binary = archive.read(bundle + info["CFBundleExecutable"])
            expected = {
                "application-identifier": team + "." + info["CFBundleIdentifier"],
                "com.apple.security.application-groups": ["group." + bundle_id],
                "get-task-allow": False,
            }
            if extension is None or extension in {
                "BroadcastUploadExtension.appex", "IntentsExtension.appex", "WidgetExtension.appex",
            }:
                expected["com.apple.developer.team-identifier"] = team
                expected["keychain-access-groups"] = [team + "." + bundle_id, "com.apple.token"]
            if extension is None:
                expected["aps-environment"] = "production"
            for entitlements in signed_entitlements(binary):
                require(entitlements == expected, "Signed entitlement mismatch: " + info["CFBundleIdentifier"])
            load_paths = macho.loaded_dylib_paths(binary)
            for install_name in (macho.INSTALL_NAME, picker.FILE_PICKER_INSTALL_NAME):
                require(load_paths.count(install_name) == int(extension is None),
                        "Compatibility dylib load mismatch: " + info["CFBundleIdentifier"])
    with tempfile.TemporaryDirectory(prefix="jg13-verify-") as tmp:
        subprocess.run(["ditto", "-x", "-k", "--norsrc", ipa, tmp], check=True)
        signed_app = Path(tmp) / root.rstrip("/")
        subprocess.run(["codesign", "--verify", "--deep", "--strict", "--all-architectures", str(signed_app)], check=True)
        verify_compatibility_payload(signed_app / "Frameworks", Path(tmp))
    print("Next performance IPA verified: bundle signatures, isolated app and keychain identities, six extensions, entitlements and dylib loads")


if __name__ == "__main__":
    if sys.argv[1:] == ["--preflight-signing"]:
        preflight_signing()
    else:
        main(sys.argv[1])
