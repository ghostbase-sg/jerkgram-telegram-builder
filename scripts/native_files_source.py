"""Preflight the materialized Files implementation, independently of the projection manifest."""
import hashlib

# Exact reviewed fragments of Source 8118f7f29a69f9d61bd074dd9401fbe4576fbdeb.
# Delimit by declarations, not line numbers. Changes here require a new Files review.
FRAGMENTS = (
    ("submodules/TelegramUI/Sources/AppDelegate.swift",
     b"enum JerkgramFilePickerCompatibility {", b"\n}\n",
     "9b68c6f5634b4317a26ef1849ba8c0ac3e63de4e0a1855b19b9d171b65b3b81c"),
    ("submodules/TelegramUI/Sources/AppDelegate.swift",
     b"    func application(_ application: UIApplication, didFinishLaunchingWithOptions", b"        _ = JerkgramFilePickerCompatibility.isReady\n",
     "ebecbcf5840661a47d0472dafde3ef62cd5808fc0ca900dfcca7a55eac2bf7c5"),
    ("submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift",
     b"    func presentICloudFileGallery(", b"                            for item in results {\n",
     "172b0da878e725fa268b13763551367e0792e103858d2e5e6b97578b8e512ef7"),
    ("submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift",
     b"private func describePickedFiles(", b"\n}\n",
     "99d6ea3a223beda7955985a41b06331a030e8bec512e1e8a5b2d959af3ae9777"),
    ("submodules/LegacyMediaPickerUI/Sources/LegacyICloudFilePicker.swift",
     b"public func presentNativeFileExport(", b"\n}\n",
     "de724dbe2465cca848603760cb81b97010ea5b08b0b9aded618b8ec5c2a03e0f"),
    ("submodules/LegacyMediaPickerUI/Sources/LegacyICloudFilePicker.swift",
     b"public enum LegacyICloudFilePickerMode {", b"                legacyController.pickerPresentationRequested(controller)\n",
     "41ef67e4705c373dbc42f167f4ac82224b8591f686586eee466f7de931a5a4b9"),
    ("submodules/LegacyMediaPickerUI/Sources/DocumentExportLifetime.swift",
     b"final class DocumentExportLifetime {", b"\n}\n",
     "c8181c1e792fa7a9c9d660354f3ec8b247aa32f17fa8744af4a15ff4d3246922"),
    ("submodules/ICloudResources/Sources/ICloudResources.swift",
     b"public func iCloudFileDescription(", b"\n}\n",
     "8d524bf87ac3cfd8231a4136a1bd1191b13e3c43e12dea19d42af95520611455"),
    ("submodules/ICloudResources/Sources/ICloudResources.swift",
     b"private final class ICloudFileResourceCopyItem:", b"\n}\n",
     "b843fff87b7a60c89151fab295c1d98611572e88969f8fcb5d3df4d96a2521eb"),
)


def check_fragment(data, start, end, expected, path):
    if data.count(start) != 1:
        raise ValueError(f"Missing or ambiguous Files anchor in {path}: {start!r}")
    lo = data.index(start)
    hi = data.find(end, lo + len(start))
    if (lo and data[lo-1:lo] != b"\n") or hi < 0:
        raise ValueError(f"Invalid Files fragment in {path}: {start!r}")
    if hashlib.sha256(data[lo:hi+len(end)]).hexdigest() != expected:
        raise ValueError(f"Files implementation changed in {path}: {start!r}")


def verify_source(root):
    for path, start, end, expected in FRAGMENTS:
        check_fragment((root / path).read_bytes(), start, end, expected, path)
