"""Audit the main-app-only, runtime-loaded Files image before and after signing."""
from collections import Counter
import hashlib
from pathlib import PurePosixPath
import plistlib
import stat
import struct
import zipfile

from jerkgram_finalize_build126_keychain_package1 import EXPECTED_SHA256 as KEYCHAIN_SHA256
from jerkgram_finalize_build128_file_picker_package1 import FILE_PICKER_NAME, FILE_PICKER_SHA256, approved_file_picker


# LC_LOAD_DYLIB, weak, re-export, upward and lazy. Even a weak load would
# run the constructor before the deployment guard on older installations.
DYLIB_LOAD_COMMANDS = {0xC, 0x80000018, 0x8000001F, 0x80000023, 0x20}
LOADER_MARKERS = (
    FILE_PICKER_NAME.encode(),
    b"Jerkgram: FilePickerFix unavailable, using native copy-in",
    b"$s6Speech13AnalyzerInputVMa",
    b"initForOpeningContentTypes:asCopy:",
    b"_dlopen", b"_dlsym",
)


def embed_picker(app):
    """The application delegate owns loading. Do not edit any Mach-O here."""
    target = app / "Frameworks" / FILE_PICKER_NAME
    target.parent.mkdir(exist_ok=True)
    data = approved_file_picker().data
    with target.open("xb") as file:
        file.write(data)
    target.chmod(0o755)


def check_loads(binary, executable):
    if len(binary) < 32 or struct.unpack_from("<II", binary) != (0xFEEDFACF, 0x0100000C):
        raise ValueError(f"Expected thin arm64 executable: {executable}")
    count, size = struct.unpack_from("<II", binary, 16)
    if not count or count > 10000 or 32 + size > len(binary):
        raise ValueError(f"Invalid Mach-O header: {executable}")
    offset = 32
    for _ in range(count):
        if offset + 8 > 32 + size:
            raise ValueError(f"Truncated command: {executable}")
        cmd, length = struct.unpack_from("<II", binary, offset)
        if length < 8 or length % 8 or offset + length > 32 + size:
            raise ValueError(f"Malformed executable commands: {executable}")
        if cmd in DYLIB_LOAD_COMMANDS:
            if length < 24:
                raise ValueError(f"Truncated library reference: {executable}")
            index = struct.unpack_from("<I", binary, offset + 8)[0]
            if index < 24 or index >= length:
                raise ValueError(f"Malformed library reference: {executable}")
            library, end, _ = binary[offset + index:offset + length].partition(b"\0")
            if not end or not library:
                raise ValueError(f"Malformed library name: {executable}")
            if library.rsplit(b"/", 1)[-1].lower() == FILE_PICKER_NAME.lower().encode():
                raise ValueError(f"Unguarded FilePickerFix startup load: {executable}")
        offset += length
    if offset != 32 + size:
        raise ValueError(f"Malformed load-command region: {executable}")


def verify_ipa(path, *, raw=False):
    with zipfile.ZipFile(path) as archive:
        members = archive.namelist()
        if len(set(members)) != len(members):
            raise ValueError("Duplicate IPA member")
        bundles = Counter()
        app = None
        images = []
        executables = []
        for name in members:
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts or "\\" in name:
                raise ValueError("Invalid archive path")
            if member.name.casefold() == FILE_PICKER_NAME.casefold():
                images.append(name)
            if not name.startswith("Payload/") or not name.endswith("/Info.plist"):
                continue
            info = plistlib.loads(archive.read(name))
            kind = info.get("CFBundlePackageType")
            if kind not in {"APPL", "XPC!", "FMWK"}:
                continue
            if kind == "APPL":
                if info.get("MinimumOSVersion") != "15.0" or len(member.parts) != 3 or not member.parent.name.endswith(".app"):
                    raise ValueError("Main app or minimum iOS changed")
                app = member.parent
            bundles[kind] += 1
            executable = info.get("CFBundleExecutable")
            if not isinstance(executable, str) or not executable or PurePosixPath(executable).name != executable:
                raise ValueError("Invalid executable name")
            executables.append(str(member.parent / executable))
        if bundles != {"APPL": 1, "XPC!": 6, "FMWK": 6} or len(set(executables)) != 13:
            raise ValueError("Unexpected app bundle topology")

        frameworks = app / "Frameworks"
        expected = str(frameworks / FILE_PICKER_NAME)
        if images != ([] if raw else [expected]):
            raise ValueError("Expected unmodified RAW or one packaged FilePickerFix in main Frameworks")
        # The approved keychain helper is a FAT image, unlike the 13 thin
        # binaries. Pin both add-ons exactly, including their command tables.
        additions = {} if raw else {expected: FILE_PICKER_SHA256,
                                    str(frameworks / "sideloadKeychainFix.dylib"): KEYCHAIN_SHA256}
        if {name for name in members if name.lower().endswith(".dylib")} != set(additions):
            raise ValueError("Unexpected packaged dynamic library set")
        for name, digest in additions.items():
            entry = archive.getinfo(name)
            if stat.S_ISLNK(entry.external_attr >> 16) or hashlib.sha256(archive.read(entry)).hexdigest() != digest:
                raise ValueError("Compatibility image identity mismatch: " + name)

        ui = str(frameworks / "TelegramUIFramework.framework/TelegramUIFramework")
        if ui not in executables:
            raise ValueError("No TelegramUI loader owner")
        for executable in executables:
            binary = archive.read(executable)
            check_loads(binary, executable)
            if executable == ui and not all(marker in binary for marker in LOADER_MARKERS):
                raise ValueError("Missing FilePickerFix loader evidence in TelegramUI")
            del binary
