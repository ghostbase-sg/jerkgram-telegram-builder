"""Exercise the real release identity against versioned Apple bundles."""
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys


IDENTITY = Path("submodules/TelegramPresentationData/Sources/JerkgramStrings.swift")
LITERAL = '    public static let build = "193"\n'
RUNTIME = '    public static let build = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "unknown"\n'


def runtime_identity(text):
    if text.count(LITERAL) != 1:
        raise ValueError("Expected one Build 193 literal in the exact source projection")
    return text.replace(LITERAL, RUNTIME)


def test_apple_runtime(source, output):
    text = runtime_identity((source / IDENTITY).read_text())
    match = re.search(r"(?ms)^public enum JerkgramReleaseIdentity \{\n.*?^\}", text)
    if match is None:
        raise RuntimeError("Expected the release identity definition")
    output.mkdir(parents=True)
    swift = output / "probe.swift"
    swift.write_text(f"""import Foundation
{match[0]}
let data = try JSONSerialization.data(withJSONObject: [
    "about": JerkgramReleaseIdentity.aboutText,
    "build": JerkgramReleaseIdentity.build,
    "analyticsVersion": JerkgramReleaseIdentity.technicalVersion,
    "displayVersion": JerkgramReleaseIdentity.displayVersion,
    "telegramBase": JerkgramReleaseIdentity.telegramBase
])
print(String(decoding: data, as: UTF8.self))
""")
    binary = output / "OrdinalProbe"
    subprocess.run(["xcrun", "swiftc", "-O", "-whole-module-optimization", str(swift), "-o", str(binary)], check=True)
    rows = []
    for label, ordinal, expected in (("app", "193", "193"), ("bump", "194", "194"),
                                     ("extension", "194", "194"), ("missing", None, "unknown"),
                                     ("invalid", 194, "unknown")):
        bundle = output / (label + (".appex" if label == "extension" else ".app")) / "Contents"
        executable = bundle / "MacOS" / binary.name
        executable.parent.mkdir(parents=True)
        shutil.copyfile(binary, executable)
        executable.chmod(0o755)
        metadata = {"CFBundleIdentifier": f"org.example.ordinal.{label}",
                    "CFBundleExecutable": binary.name, "CFBundlePackageType": "XPC!" if label == "extension" else "APPL"}
        if ordinal is not None:
            metadata["CFBundleVersion"] = ordinal
        (bundle / "Info.plist").write_bytes(plistlib.dumps(metadata))
        row = json.loads(subprocess.check_output([str(executable)]))
        if (row["build"] != expected or f"\nBuild {expected}\n" not in row["about"]
                or row["displayVersion"] != "1.3.0 beta 1" or row["analyticsVersion"] != "1.3.0-beta.1"
                or row["telegramBase"] != "13.5"):
            raise ValueError(f"Wrong bundle release identity in {label}: {row}")
        rows.append(dict(label=label, binary_sha256=hashlib.sha256(executable.read_bytes()).hexdigest(), **row))
    (output / "runtime.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    source, output = map(lambda value: Path(value).resolve(), sys.argv[1:])
    test_apple_runtime(source, output)
