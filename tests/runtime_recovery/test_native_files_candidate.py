"""Non-runnable, in-memory Mach-O fixtures for the Winter Files packaging gates."""
import io
from pathlib import Path
import plistlib
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import native_files as audit
import jerkgram_finalize_build126_keychain_package1 as keychain
import jerkgram_finalize_build128_file_picker_package1 as picker

APP = "Payload/Telegram.app/"
UI = APP + "Frameworks/TelegramUIFramework.framework/TelegramUIFramework"
PICKER = APP + "Frameworks/FilePickerFix.dylib"
KEYCHAIN = APP + "Frameworks/sideloadKeychainFix.dylib"


def image(command=None, markers=()):
    if command is None:
        command = struct.pack("<II16s", 0x1B, 24, b"example")
    return (struct.pack("<8I", 0xFEEDFACF, 0x0100000C, 0, 2, 1, len(command), 0, 0)
            + command + b"\0".join(markers))


def members(raw=False):
    items = {}

    def add(kind, path, executable):
        items[path + "Info.plist"] = plistlib.dumps(dict(CFBundlePackageType=kind,
            CFBundleExecutable=executable, MinimumOSVersion="15.0"))
        items[path + executable] = image(markers=audit.LOADER_MARKERS if path + executable == UI else ())

    add("APPL", APP, "Telegram")
    for n in range(6):
        name = f"X{n}"
        add("XPC!", APP + f"PlugIns/{name}.appex/", name)
        name = f"F{n}" if n else "TelegramUIFramework"
        add("FMWK", APP + f"Frameworks/{name}.framework/", name)
    if not raw:
        items[PICKER] = picker.FILE_PICKER_ASSET.read_bytes()
        items[KEYCHAIN] = keychain.ASSET.read_bytes()
    return items


def fixture(entries):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return data


class FilesTests(unittest.TestCase):
    def test_exact_pinned_image_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            app = Path(root) / "app"
            app.mkdir()
            image_path = app / "Frameworks/FilePickerFix.dylib"
            audit.embed_picker(app)
            self.assertEqual(image_path.read_bytes(), picker.approved_file_picker().data)
            self.assertEqual(image_path.stat().st_mode & 0o777, 0o755)
            with self.assertRaises(FileExistsError):
                audit.embed_picker(app)
            with patch.object(picker, "FILE_PICKER_ASSET", Path(root) / "bad"):
                with self.assertRaises(RuntimeError):
                    audit.embed_picker(app)
                picker.FILE_PICKER_ASSET.write_bytes(b"other")
                with self.assertRaises(RuntimeError):
                    audit.embed_picker(app)

    def test_clean_raw_and_packaged_are_distinct(self):
        for raw in [True, False]:
            data = fixture(members(raw).items())
            audit.verify_ipa(data, raw=raw)
            with self.assertRaises(ValueError):
                audit.verify_ipa(data, raw=not raw)

    def test_missing_duplicate_moved_changed_or_extra_image(self):
        for mode in ["missing", "duplicate", "moved", "changed", "extra", "renamed", "alias", "keychain"]:
            with self.subTest(mode=mode), warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                contents = members()
                original = contents.pop(PICKER)
                if mode != "missing" and mode != "moved":
                    contents[PICKER] = original + (b"!" if mode == "changed" else b"")
                if mode in ("extra", "moved"):
                    contents[APP + "PlugIns/X0.appex/FilePickerFix.dylib"] = original
                if mode == "alias":
                    contents[PICKER.lower()] = original
                if mode == "renamed":
                    contents[PICKER.replace("FilePickerFix", "Copy")] = original
                if mode == "keychain":
                    contents[KEYCHAIN] = original
                entries = list(contents.items())
                if mode == "duplicate":
                    entries.append((PICKER, original))
                with self.assertRaises(ValueError):
                    audit.verify_ipa(fixture(entries))

    def test_reject_all_unguarded_launches(self):
        for path in [APP + "Telegram", UI, APP + "PlugIns/X0.appex/X0"]:
            for kind in audit.DYLIB_LOAD_COMMANDS:
                with self.subTest(path=path, kind=kind):
                    command = keychain.dylib_command(picker.FILE_PICKER_INSTALL_NAME)
                    contents = members()
                    contents[path] = image(struct.pack("<I", kind) + command[4:], audit.LOADER_MARKERS)
                    with self.assertRaisesRegex(ValueError, "Unguarded"):
                        audit.verify_ipa(fixture(contents.items()))

    def test_missing_loader_markers(self):
        for marker in audit.LOADER_MARKERS:
            with self.subTest(marker=marker):
                contents = members()
                contents[UI] = image(markers=[m for m in audit.LOADER_MARKERS if m != marker])
                with self.assertRaisesRegex(ValueError, "loader evidence"):
                    audit.verify_ipa(fixture(contents.items()))

    def test_reject_invalid_topology_and_headers(self):
        for mode in ["missing", "os", "cpu", "invalid", "size", "name"]:
            with self.subTest(mode=mode):
                m = members()
                if mode == "missing":
                    del m[APP + "PlugIns/X0.appex/Info.plist"]
                if mode == "os":
                    key = APP + "Info.plist"
                    m[key] = plistlib.dumps(dict(plistlib.loads(m[key]), MinimumOSVersion="26.0"))
                if mode == "cpu":
                    m[APP + "Telegram"] = image()[:4] + bytes(52)
                if mode == "invalid":
                    m[APP + "Telegram"] = image()[:16]
                if mode == "size":
                    m[APP + "Telegram"] = image(struct.pack("<II", 12, 72))
                if mode == "name":
                    m[APP + "Telegram"] = image(struct.pack("<III12s8s", 12, 32, 24, b"", b"bad-name"))
                with self.assertRaises(ValueError):
                    audit.verify_ipa(fixture(m.items()))


if __name__ == "__main__":
    unittest.main()
