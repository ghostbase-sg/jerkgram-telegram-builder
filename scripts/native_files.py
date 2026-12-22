"""Audit the main-app-only, runtime-loaded Files image before and after signing."""
from collections import Counter
import hashlib
from pathlib import PurePosixPath
import plistlib
import re
import stat
import struct
import unicodedata
import zipfile

from jerkgram_finalize_build126_keychain_package1 import EXPECTED_SHA256 as KEYCHAIN_SHA256
from jerkgram_finalize_build128_file_picker_package1 import FILE_PICKER_NAME, FILE_PICKER_SHA256, approved_file_picker
from native_files_loader import check_loader, SPEECH, FAILURE


# LC_LOAD_DYLIB, weak, re-export, upward and lazy. Even a weak load would
# run the constructor before the deployment guard on older installations.
DYLIB_LOAD_COMMANDS = {0xC, 0x80000018, 0x8000001F, 0x80000023, 0x20}
PICKER_LITERAL = re.compile(re.escape(FILE_PICKER_NAME.encode()), re.IGNORECASE)
LOADER_MARKERS = (
    FILE_PICKER_NAME.encode(),
    FAILURE,
    b"$s6Speech13AnalyzerInputVMa",
    b"initForOpeningContentTypes:asCopy:",
    b"_dlopen", b"_dlsym",
)
MACH_HEADERS = {value.to_bytes(4, order)
                for value in (0xfeedface, 0xfeedfacf, 0xcafebabe, 0xcafebabf)
                for order in ("little", "big")}


def embed_picker(app):
    """The application delegate owns loading. Do not edit any Mach-O here."""
    target = app / "Frameworks" / FILE_PICKER_NAME
    target.parent.mkdir(exist_ok=True)
    data = approved_file_picker().data
    with target.open("xb") as file:
        file.write(data)
    target.chmod(0o755)


def check_loads(binary, executable, kind):
    if len(binary) < 32 or struct.unpack_from("<II", binary) != (0xFEEDFACF, 0x0100000C):
        raise ValueError(f"Expected thin arm64 executable: {executable}")
    count, size = struct.unpack_from("<II", binary, 16)
    if not count or count > 10000 or 32 + size > len(binary):
        raise ValueError(f"Invalid Mach-O header: {executable}")
    offset = 32
    commands = []
    targets = []
    speech = False
    for _ in range(count):
        if offset + 8 > 32 + size:
            raise ValueError(f"Truncated command: {executable}")
        cmd, length = struct.unpack_from("<II", binary, offset)
        if length < 8 or length % 8 or offset + length > 32 + size:
            raise ValueError(f"Malformed executable commands: {executable}")
        commands.append((cmd, offset, length))
        if cmd == 0x32:  # LC_BUILD_VERSION
            if length < 24 or 24 + 8 * struct.unpack_from("<I", binary, offset+20)[0] > length:
                raise ValueError(f"Truncated build version: {executable}")
            targets.append(struct.unpack_from("<II", binary, offset+8))
        elif cmd == 0x25:  # LC_VERSION_MIN_IPHONEOS
            if length < 16:
                raise ValueError(f"Truncated iOS version: {executable}")
            targets.append((2, struct.unpack_from("<I", binary, offset+8)[0]))
        elif cmd in (0x24, 0x2f, 0x30):  # LC_VERSION_MIN_MACOSX, TVOS, WATCHOS
            raise ValueError(f"Non-iOS target command: {executable}")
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
            if cmd == 0xC and library == SPEECH:
                speech = True
        offset += length
    if offset != 32 + size:
        raise ValueError(f"Malformed load-command region: {executable}")
    if targets != [(2, 15 << 16)] or struct.unpack_from("<I", binary, 12)[0] != (6 if kind == "FMWK" else 2):
        raise ValueError(f"Unexpected iOS target or image type: {executable}")
    return commands, speech


def verify_ipa(path, *, raw=False):
    with zipfile.ZipFile(path) as archive:
        members = archive.namelist()
        if len(set(members)) != len(members):
            raise ValueError("Duplicate IPA member")
        bundles = Counter()
        app = None
        images = []
        executables = {}
        canonical = set()
        regular = set()
        parents = set()
        for entry in archive.infolist():
            name = entry.filename
            member = PurePosixPath(name)
            if (not member.parts or member.is_absolute() or ".." in member.parts or "\\" in name
                    or name != str(member) + ("/" if entry.is_dir() else "") or name != entry.orig_filename):
                raise ValueError("Invalid archive path")
            normalized = unicodedata.normalize("NFC", str(member)).casefold()
            if normalized in canonical:
                raise ValueError("IPA path alias: " + name)
            canonical.add(normalized)
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError("IPA symlink: " + name)
            if entry.is_dir():
                if entry.file_size:
                    raise ValueError("Nonempty IPA directory entry: " + name)
                if stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFDIR):
                    raise ValueError("Invalid IPA directory type: " + name)
            else:
                if stat.S_ISDIR(entry.external_attr >> 16):
                    raise ValueError("Invalid IPA file type: " + name)
                regular.add(normalized)
            parent = normalized.rpartition("/")[0]
            while parent and parent not in parents:
                parents.add(parent)
                parent = parent.rpartition("/")[0]
            if member.name.casefold() == FILE_PICKER_NAME.casefold():
                images.append(name)
            if not name.startswith("Payload/") or not name.endswith("/Info.plist"):
                continue
            info = plistlib.loads(archive.read(name))
            kind = info.get("CFBundlePackageType")
            if kind not in {"APPL", "XPC!", "FMWK"}:
                continue
            if info.get("MinimumOSVersion") != "15.0":
                raise ValueError("Minimum iOS changed: " + name)
            if kind == "APPL":
                if len(member.parts) != 3 or not member.parent.name.endswith(".app"):
                    raise ValueError("Unexpected main application path")
                app = member.parent
            bundles[kind] += 1
            executable = info.get("CFBundleExecutable")
            if not isinstance(executable, str) or executable in ("", ".", "..") or PurePosixPath(executable).name != executable:
                raise ValueError("Invalid executable name")
            executables[str(member.parent / executable)] = kind
        if regular & parents:
            raise ValueError("IPA file used as directory")
        if bundles != {"APPL": 1, "XPC!": 6, "FMWK": 6} or len(set(executables)) != 13:
            raise ValueError("Unexpected app bundle topology")

        frameworks = app / "Frameworks"
        for name, kind in executables.items():
            parent = PurePosixPath(name).parent
            if ((kind == "FMWK" and (parent.parent != frameworks or parent.suffix != ".framework"))
                    or (kind == "XPC!" and (parent.parent != app / "PlugIns" or parent.suffix != ".appex"))):
                raise ValueError("Unexpected executable location: " + name)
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
            if name == expected and (entry.external_attr >> 16) != (stat.S_IFREG | 0o755):
                raise ValueError("Expected a regular 0755 FilePickerFix")
            if hashlib.sha256(archive.read(entry)).hexdigest() != digest:
                raise ValueError("Compatibility image identity mismatch: " + name)
        # Also reject an accidental second copy with no .dylib suffix.
        for entry in archive.infolist():
            if entry.is_dir() or entry.filename in additions or entry.filename in executables:
                continue
            with archive.open(entry) as stream:
                if stream.read(4) in MACH_HEADERS:
                    raise ValueError("Unregistered Mach-O image: " + entry.filename)

        ui = str(frameworks / "TelegramUIFramework.framework/TelegramUIFramework")
        if ui not in executables:
            raise ValueError("No TelegramUI loader owner")
        for executable, kind in executables.items():
            if executable not in members:
                raise ValueError("Missing executable: " + executable)
            binary = archive.read(executable)
            commands, speech = check_loads(binary, executable, kind)
            if executable == ui:
                if not speech or not all(marker in binary for marker in LOADER_MARKERS):
                    raise ValueError("Missing FilePickerFix loader evidence in TelegramUI")
                check_loader(binary, commands)
            elif PICKER_LITERAL.search(binary):
                raise ValueError("FilePickerFix reference outside TelegramUI: " + executable)
            del binary
