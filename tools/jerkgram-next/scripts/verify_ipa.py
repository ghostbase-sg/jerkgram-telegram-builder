"""Verify signed entitlement payloads and dylib load commands against Build 183."""
import json
import os
from pathlib import Path
import plistlib
import struct
import subprocess
import sys
import tempfile
import zipfile

import jerkgram_finalize_build126_keychain_package1 as macho
import jerkgram_finalize_build128_file_picker_package1 as picker
from package_jg13 import COMPATIBILITY_DYLIBS, ROOT, EXTENSIONS, require, sha256_file, verify


def verify_compatibility_payload(frameworks, expected):
    require(expected.keys() == set(COMPATIBILITY_DYLIBS), "Missing or unexpected signed dylib in packaging manifest")
    for name in COMPATIBILITY_DYLIBS:
        library = frameworks / name
        require(sha256_file(library) == expected[name], "Packaged signed dylib hash mismatch: " + name)
        subprocess.run(["codesign", "--verify", "--strict", "--all-architectures", str(library)], check=True)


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
    ipa = Path(ipa)
    manifest = json.loads(ipa.with_suffix(".dylibs.json").read_text())
    require(manifest["ipa"] == ipa.name, "Packaging manifest belongs to a different IPA")
    for field, env in (("ci_commit", "GITHUB_SHA"), ("ci_run_id", "GITHUB_RUN_ID"), ("ci_run_attempt", "GITHUB_RUN_ATTEMPT")):
        if os.environ.get(env) is not None:
            require(manifest[field] == os.environ[env], "Packaging manifest does not belong to this CI attempt")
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
        subprocess.run(["ditto", "-x", "-k", "--norsrc", str(ipa), tmp], check=True)
        signed_app = Path(tmp) / root.rstrip("/")
        verify_compatibility_payload(signed_app / "Frameworks", manifest["signed_dylib_sha256"])
        subprocess.run(["codesign", "--verify", "--deep", "--strict", "--all-architectures", str(signed_app)], check=True)
    print("Next performance IPA verified: bundle signatures, isolated app and keychain identities, six extensions, entitlements and dylib loads")


if __name__ == "__main__":
    main(sys.argv[1])
