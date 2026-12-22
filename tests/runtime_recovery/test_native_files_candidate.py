"""Non-runnable, in-memory Mach-O fixtures for the Winter Files packaging gates."""
import hashlib
import io
from pathlib import Path
import plistlib
import stat
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_files as audit
import native_files_loader as loader
from native_files_source import check_fragment
from native_files_fixture import IOS, LINK, ui_fixture
import jerkgram_finalize_build126_keychain_package1 as keychain
import jerkgram_finalize_build128_file_picker_package1 as picker

APP = "Payload/Telegram.app/"
UI = APP + "Frameworks/TelegramUIFramework.framework/TelegramUIFramework"
PICKER = APP + "Frameworks/FilePickerFix.dylib"
KEYCHAIN = APP + "Frameworks/sideloadKeychainFix.dylib"


def image(command=None, markers=(), kind=2):
    commands = [IOS]
    if command is not None:
        commands.append(command)
    return (struct.pack("<8I", 0xFEEDFACF, 0x0100000C, 0, kind, len(commands), sum(map(len, commands)), 0, 0)
            + b"".join(commands) + b"\0".join(markers))


def members(raw=False):
    items = {}

    def add(kind, path, executable):
        items[path + "Info.plist"] = plistlib.dumps(dict(CFBundlePackageType=kind,
            CFBundleExecutable=executable, MinimumOSVersion="15.0"))
        items[path + executable] = ui_fixture() if path + executable == UI else image(kind=6 if kind == "FMWK" else 2)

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


def fixture(entries, modes=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, content in entries:
            entry = zipfile.ZipInfo(name)
            entry.external_attr = (modes or {}).get(name, stat.S_IFREG | (0o755 if name == PICKER else 0o644)) << 16
            archive.writestr(entry, content)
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
                contents[UI] = ui_fixture().replace(marker, b"?" * len(marker))
                with self.assertRaisesRegex(ValueError, "Missing FilePickerFix loader evidence"):
                    audit.verify_ipa(fixture(contents.items()))

    def test_fragments_allow_unrelated_changes_only(self):
        begin, end = b"func review()", b"\n}\n"
        block = begin + b" {\n    ready()" + end
        expected = hashlib.sha256(block).hexdigest()

        def verify(data):
            check_fragment(data, begin, end, expected, "Review.swift")

        verify(b"// unrelated\n" + block + b"// other code\n")
        for data in (b"", block[:-2], block * 2, b"// " + block, block.replace(b"ready()", b"changed()")):
            with self.subTest(data=data), self.assertRaises(ValueError):
                verify(data)

    def test_reject_string_only_loader_invalid_arguments_and_bad_branches(self):
        contents = members()
        contents[UI] = ui_fixture(shift=0x304)
        audit.verify_ipa(fixture(contents.items()))
        for fault in ("strings only", "weak", "no Speech", "wrong import", "version", "speech flags", "handle",
                      "picker flags", "lookup argument", "filename", loader.VERSION, b"_dlopen", b"_dlsym", loader.IMP):
            with self.subTest(fault=fault):
                contents[UI] = (image(LINK, audit.LOADER_MARKERS, kind=6)
                                if fault == "strings only" else ui_fixture(fault))
                with self.assertRaisesRegex(ValueError, "loader evidence"):
                    audit.verify_ipa(fixture(contents.items()))

    def test_require_url_and_speech_ownership_on_both_picker_branches(self):
        failures = {
            "wrong append": "missing guarded calls",
            "bad chained import": "missing loader targets",
            "truncated speech guard": "missing zero-result guard",
            "wrong receiver": "unexpected URL.path receiver",
            "wrong path": "unexpected UTF8 source",
            "wrong cstring": "unexpected picker path",
            "immediate close": "missing or repeated cleanup",
            "missing guard": "missing guarded calls",
            "wrong guard": "missing picker handle guard",
            "inverted guard": "missing picker result handling",
            "wrong log": "wrong URL filename or failure log argument",
            "overwrite speech": "dlclose must receive the Speech handle",
            "close picker": "dlclose must receive the Speech handle",
            "double close": "missing or repeated cleanup",
            "missing failure cleanup": "unexpected exit before Speech cleanup",
            "bad failure cleanup": "dlclose must receive the Speech handle",
        }
        for fault, reason in failures.items():
            contents = members()
            contents[UI] = ui_fixture(fault)
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, reason):
                audit.verify_ipa(fixture(contents.items()))

    def test_reject_path_aliases_hidden_images_and_bad_modes(self):
        for raw in (False, True):
            content = members(raw)
            for name, data in [(APP + "./Resources/readme", b"other"), (UI.lower(), b"other"),
                               (APP + "Resources/extra", picker.FILE_PICKER_ASSET.read_bytes()),
                               (APP + "Resources/renamed", keychain.ASSET.read_bytes())]:
                with self.subTest(raw=raw, name=name), self.assertRaises(ValueError):
                    audit.verify_ipa(fixture([*content.items(), (name, data)]), raw=raw)
            with self.assertRaisesRegex(ValueError, "symlink"):
                audit.verify_ipa(fixture(content.items(), {UI: stat.S_IFLNK | 0o755}), raw=raw)
        for mode in (stat.S_IFREG | 0o644, stat.S_IFIFO | 0o755, 0o755):
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, "0755"):
                audit.verify_ipa(fixture(members().items(), {PICKER: mode}))

    def test_reject_target_drift(self):
        for name in (APP + "PlugIns/X0.appex/", APP + "Frameworks/F1.framework/"):
            contents = members()
            info = plistlib.loads(contents[name + "Info.plist"])
            path = name + info["CFBundleExecutable"]
            original = contents[path]
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "iOS target"):
                contents[path] = original.replace(IOS, struct.pack("<6I", 0x32, 24, 7, 15 << 16, 0, 0))
                audit.verify_ipa(fixture(contents.items()))
            contents[path] = original
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Minimum iOS"):
                contents[name + "Info.plist"] = plistlib.dumps(dict(info, MinimumOSVersion="26.0"))
                audit.verify_ipa(fixture(contents.items()))

    def test_reject_other_os_commands_alongside_ios(self):
        for command in (0x24, 0x2f, 0x30, 0x25, 0x32):
            contents = members()
            extra = IOS if command == 0x32 else struct.pack("<4I", command, 16, 15 << 16, 0)
            contents[APP + "Telegram"] = image(extra)
            with self.subTest(command=command), self.assertRaisesRegex(ValueError, "iOS target"):
                audit.verify_ipa(fixture(contents.items()))

    def test_ipa_directories_are_empty_and_never_files(self):
        for raw in (False, True):
            entries = list(members(raw).items())
            directory = APP + "Resources/"
            modes = {directory: stat.S_IFDIR | 0o755}
            audit.verify_ipa(fixture([*entries, (directory, b"")], modes), raw=raw)
            with self.assertRaisesRegex(ValueError, "Nonempty IPA directory"):
                audit.verify_ipa(fixture([*entries, (directory, image())], modes), raw=raw)
            for name in (APP + "Frameworks", (APP + "Frameworks").upper(), APP + "PlugIns/X0.appex"):
                for items in ([(name, b""), *entries], [*entries, (name, b"")]):
                    with self.subTest(raw=raw, name=name), self.assertRaisesRegex(ValueError, "file used as directory"):
                        audit.verify_ipa(fixture(items), raw=raw)

    def test_reject_additional_loader_owner(self):
        for path in (APP + "Telegram", APP + "PlugIns/X0.appex/X0", APP + "Frameworks/F1.framework/F1"):
            for name in (picker.FILE_PICKER_NAME, picker.FILE_PICKER_NAME.lower(), picker.FILE_PICKER_NAME.swapcase()):
                contents = members()
                contents[path] += name.encode() + b"\0"
                with self.subTest(path=path, name=name), self.assertRaisesRegex(ValueError, "outside TelegramUI"):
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
