#!/usr/bin/env python3
"""Verify obsolete Files startup component is absent from a diagnostic IPA."""
import plistlib
import struct
import sys
import zipfile
from pathlib import PurePosixPath


OBSOLETE = "FilePickerFix.dylib"
DYLIB_LOAD_COMMANDS = {0xC, 0x80000018, 0x8000001F, 0x80000023, 0x20}


def verify_ipa(path):
    with zipfile.ZipFile(path) as archive:
        members = archive.namelist()
        if any(PurePosixPath(name).name == OBSOLETE for name in members):
            raise ValueError("Obsolete Files startup component remains in the IPA")
        executable_count = 0
        main_count = 0
        for name in members:
            if not name.startswith("Payload/") or not name.endswith("/Info.plist"):
                continue
            info = plistlib.loads(archive.read(name))
            kind = info.get("CFBundlePackageType")
            if kind not in {"APPL", "XPC!", "FMWK"}:
                continue
            executable = str(PurePosixPath(name).parent / info["CFBundleExecutable"])
            if kind == "APPL":
                if info.get("MinimumOSVersion") != "15.0":
                    raise ValueError("Minimum iOS changed")
                main_count += 1
            b = archive.read(executable)
            if b[:4] != b"\xcf\xfa\xed\xfe":
                raise ValueError(f"Expected thin arm64 executable: {executable}")
            ncmd, size = struct.unpack_from("<II", b, 16)
            offset = 32
            for _ in range(ncmd):
                cmd, length = struct.unpack_from("<II", b, offset)
                if length < 8 or offset + length > 32 + size:
                    raise ValueError(f"Malformed executable commands: {executable}")
                if cmd in DYLIB_LOAD_COMMANDS:
                    index = struct.unpack_from("<I", b, offset + 8)[0]
                    if index < 24 or index >= length:
                        raise ValueError(f"Malformed library reference: {executable}")
                    library = b[offset + index:offset + length].split(b"\0", 1)[0]
                    if library.rsplit(b"/", 1)[-1] == OBSOLETE.encode():
                        raise ValueError(f"Obsolete startup library still referenced: {executable}")
                offset += length
            if offset != 32 + size:
                raise ValueError(f"Malformed load-command region: {executable}")
            executable_count += 1
        if main_count != 1 or executable_count != 13:
            raise ValueError("Unexpected app bundle topology")
    print("PASS: 13 executable bundles, iOS 15.0 minimum, obsolete startup component absent")


if __name__ == "__main__":
    verify_ipa(sys.argv[1])
