"""Measure isolated release iterations after the Apple boundary controls pass."""
from collections import Counter
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import time
import zipfile

from settings2_apple_boundary import PACKAGE, boundary_consumers, flags_for_number, install, replace
from settings2_compact_log import fields, first, swift_actions, varint
from settings2_phase1 import APP, ROOT, configured_coverage, verify_public_source
from settings2_version_boundary import IDENTITY, runtime_identity


PRODUCER = f"//{PACKAGE}:provider"
SIGN_BUILD_TARGETS = {"APPL": ".app", "XPC!": ".appex", "FMWK": ".framework"}


def document_bundles(ipa, ordinal):
    result = {}
    with zipfile.ZipFile(ipa) as archive:
        for path in archive.namelist():
            if not path.startswith("Payload/") or not path.endswith("/Info.plist"):
                continue
            metadata = plistlib.loads(archive.read(path))
            kind = metadata.get("CFBundlePackageType")
            ending = SIGN_BUILD_TARGETS.get(kind)
            if ending is None or not str(Path(path).parent).endswith(ending):
                continue
            if path in result or metadata.get("CFBundleVersion") != str(ordinal) or metadata.get("CFBundleShortVersionString") != "13.5":
                raise ValueError(f"Unexpected signed-bundle identity: {path}")
            result[path] = {key: metadata[key] for key in ("CFBundleIdentifier", "CFBundleVersion", "CFBundleShortVersionString", "CFBundlePackageType")}
    if Counter(row["CFBundlePackageType"] for row in result.values()) != {"APPL": 1, "XPC!": 6, "FMWK": 6}:
        raise ValueError("Build 193 executable-bundle topology changed")
    return result


def swift_spawns(path):
    swift, links = [], []
    with subprocess.Popen(["zstd", "-dc", str(path)], stdout=subprocess.PIPE) as process:
        while (size := varint(process.stdout)) is not None:
            payload = process.stdout.read(size)
            if len(payload) != size:
                raise RuntimeError(f"Truncated execution evidence in {path}")
            entry = fields(payload)
            if entry[7]:
                spawn = fields(first(entry, 7))
                mnemonic = first(spawn, 8)
                if mnemonic in (b"SwiftCompile", b"ObjcLink", b"CppLink"):
                    result = swift if mnemonic == b"SwiftCompile" else links
                    result.append((first(spawn, 7).decode(), first(fields(first(spawn, 16)), 1).decode(),
                                   bool(first(spawn, 12, 0))))
        if process.wait() or len(swift) < 600 or not links or any(not digest for _, digest, _ in swift + links):
            raise RuntimeError(f"Incomplete Swift or linker execution evidence in {path}")
    return swift, links


def compile_case(source, output, cache, ordinal, timeout):
    output.mkdir()
    log = output / "spawn.zst"
    start = time.monotonic()
    command = [sys.executable, "-B", str(ROOT / "tools/jg-build/build.py"), "compile", "--mode", "public",
               "--bazel", "bazelisk", "--disk-cache", str(cache), "--profile", str(output / "profile.gz"),
               "--execution-log", str(log), "--metrics", str(output / "metrics.json"), "--",
               *flags_for_number(ordinal), "--nouse_action_cache", "--nokeep_going",
               "--experimental_profile_additional_tasks=worker_execution", APP]
    subprocess.run(command, cwd=source, check=True, timeout=timeout)
    compiled = source / "bazel-bin/Telegram/Telegram.ipa"
    (output / "bundle-ordinals.json").write_text(json.dumps(document_bundles(compiled, ordinal), indent=2) + "\n")
    shutil.copyfile(compiled, output / "Telegram.ipa")
    swift, links = swift_spawns(log)
    return {"wall_seconds": round(time.monotonic() - start, 3), "swift": swift, "links": links}


def main():
    source, results, cache = (Path(argument).resolve() for argument in sys.argv[1:])
    if not (cache / "ac").is_dir() or not (cache / "cas").is_dir() or not any((cache / "ac").iterdir()):
        raise RuntimeError("Expected an independently restored Build 193 cache")
    verify_public_source(source)
    identity = source / IDENTITY
    identity.write_text(runtime_identity(identity.read_text()))
    policy = install(source, controls=False) / "Policy.swift"
    # All original candidate owners remain covered by the configured app, the
    # standard native checks are run by the workflow before the overlay.
    results.mkdir(parents=True, exist_ok=True)
    boundary_consumers(source, results / "release-graph")
    configured_coverage(source, "bazelisk", flags_for_number(193), results)
    reports = {}
    keys_by_case = {}
    for case, ordinal, timeout in (("migration", 193, 7200), ("ordinal", 194, 2100), ("body", 194, 2100)):
        if case == "body":
            before = "return !hideNames || (ownsSource && !channelRestricted && copyProtectionEnabled != true)"
            after = "if !hideNames { return true }\n        return ownsSource && !channelRestricted && !(copyProtectionEnabled ?? false)"
            policy.write_text(replace(policy.read_text(), before, after))
        case_dir = results / case
        case_report = compile_case(source, case_dir, cache, ordinal, timeout)
        rows = case_report.pop("swift")
        links = case_report.pop("links")
        (case_dir / "link-keys.json").write_text(json.dumps(links, indent=2) + "\n")
        keys_by_case[case] = Counter((label, digest) for label, digest, _ in rows)
        (case_dir / "swift-keys.json").write_text(json.dumps(rows, indent=2) + "\n")
        producer = swift_actions(case_dir / "spawn.zst", [PRODUCER])[PRODUCER]
        case_report.update(swift_count=len(rows), misses=[label for label, _, hit in rows if not hit], provider=producer,
                           link_misses=[label for label, _, hit in links if not hit])
        reports[case] = case_report
        (results / "comparison.json").write_text(json.dumps(reports, indent=2) + "\n")
        if case == "ordinal":
            if case_report["misses"] or keys_by_case[case] != keys_by_case["migration"]:
                raise RuntimeError("Ordinal-only iteration changed a Swift action key or recompiled Swift")
        elif case == "body":
            changed = set(label.removeprefix("@@") for label, _ in keys_by_case[case] - keys_by_case["ordinal"])
            if changed != {PRODUCER} or [label.removeprefix("@@") for label in case_report["misses"]] != [PRODUCER] or producer["hit"]:
                raise RuntimeError("Body-only iteration recompiled a Swift consumer or reused a stale producer")
            if producer["outputs"] == reports["ordinal"]["provider"]["outputs"] or not case_report["link_misses"]:
                raise RuntimeError("Body-only iteration did not demonstrate changed output and relinking")


if __name__ == "__main__":
    main()
