"""Serial A/A then A/C incremental controls using Official's pinned Bazel toolchain.
All source edits and output bases are in per-run scratch. Only explicit fixture
targets or the named ordinary SwiftSignalKit library may be built.
"""
from collections import Counter
import gzip
import re
import shutil
import json
import os
from pathlib import Path
import subprocess
import time

from prepare import BAZEL, SCRATCH, EVIDENCE, SOURCE, FIXTURE, HERE, sha, write_json
from compact import read_actions

PKG = "//" + FIXTURE
DIR = SOURCE / FIXTURE
COMMON = [
    "-c", "opt", "--xcode_version=27.1", "--jobs=3",
    "--remote_cache=", "--remote_executor=",
    f"--repository_cache={SCRATCH / 'repository-cache'}",
    "--nokeep_going", "--check_direct_dependencies=off",
]
IOS = ["--ios_minimum_os=15.0", "--cpu=ios_arm64", "--ios_multi_cpus=arm64",
       "--platforms=@build_bazel_apple_support//platforms:ios_arm64"]
CASES = [
    "swift_body", "public_api", "dependent_type", "c_body", "objc_body",
    "cpp_body", "native_header", "resource_only", "incompatible_api",
]
EXPECTED = {"baseline": 29, "aa": 29, "disk_restore": 29,
            "swift_body": 31, "public_api": 29, "dependent_type": 29,
            "c_body": 33, "objc_body": 31, "cpp_body": 37, "native_header": 29,
            "resource_only": 29}

def apply_case(directory, variant, case):
    """Always reset to the exact frozen fixture before one change."""
    for file in (HERE / "fixture").rglob("*"):
        if file.is_file():
            dest = directory / file.relative_to(HERE / "fixture")
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_bytes() != file.read_bytes():
                dest.write_bytes(file.read_bytes())
    provider = "DirectProvider.swift" if variant == "A" else "SeparateProvider.swift"
    def change(path, old, new):
        p = directory / path
        s = p.read_text()
        assert s.count(old) == 1, (path, old)
        p.write_text(s.replace(old, new))
    if case == "swift_body":
        change(provider, "input + 2", "input + 4")
    elif case == "public_api":
        p = directory / provider
        p.write_text(p.read_text() + "\npublic func publicMarker() -> Int { return 7 }\n")
    elif case == "dependent_type":
        change(provider, "let value: Int", "let value: Int64")
        change(provider, "self.value = value", "self.value = Int64(value)")
    elif case == "c_body":
        change("arithmetic.c", "x + 3", "x + 5")
    elif case == "objc_body":
        change("bridge.m", " + 1;", " + 3;")
    elif case == "cpp_body":
        change("multiply.cpp", "x * 2", "x * 3")
    elif case == "native_header":
        change("bridge.h", "int32_t jg_native_value", "#define JG2_HEADER_VERSION 2\nint32_t jg_native_value")
    elif case == "resource_only":
        change("catalog.txt", "en=Hello", "en=Hi")
    elif case == "incompatible_api":
        change(provider, "func quantity(", "func removedQuantity(")
    else:
        assert case in ("baseline", "aa", "disk_restore"), case

def action_key_rows(path):
    d = json.loads(path.read_text())
    labels = {str(t["id"]): t.get("label") for t in d.get("targets", [])}
    return [{"target": labels.get(str(a.get("targetId"))), "mnemonic": a.get("mnemonic"),
             "action_key": a.get("actionKey"), "configuration_id": a.get("configurationId"),
             "output_ids": a.get("outputIds")} for a in d.get("actions", [])]

def invoke(args, logfile, expected=None):
    # stderr and stdout separated so JSON stdout is exact.
    start = time.monotonic()
    with logfile.open("wb") as out, logfile.with_suffix(logfile.suffix + ".err").open("wb") as err:
        print("+", " ".join(map(str, args)), flush=True)
        result = subprocess.run(list(map(str, args)), cwd=SOURCE, stdout=out, stderr=err)
    row = {"command": list(map(str, args)), "exit": result.returncode, "seconds": time.monotonic() - start}
    if expected is not None and result.returncode != expected:
        print(logfile.with_suffix(logfile.suffix + ".err").read_text(errors="replace")[-6000:], flush=True)
        raise RuntimeError(f"unexpected exit {result.returncode} for {logfile}")
    return row

def start_args(base):
    return [str(BAZEL), "--nosystem_rc", "--nohome_rc",
            f"--output_user_root={SCRATCH / 'bazel-user'}", f"--output_base={base}"]

def critical_path(folder):
    # Bazel 9 removed analyze-profile. Read its native Chrome trace and console summary.
    with gzip.open(folder / "profile.gz", "rt") as source:
        events = json.load(source)["traceEvents"]
    parts = [e for e in events if e.get("cat") == "critical path component"]
    match = re.search(r"Critical Path: ([0-9.]+)s", (folder / "build.log.err").read_text(errors="replace"))
    result = {"reported_seconds": float(match[1]) if match else None, "components": parts}
    write_json(folder / "critical-path.json", result)
    return result["reported_seconds"]

def main():
    assert json.loads((EVIDENCE / "b0.json").read_text())["status"] == "ready_for_isolated_library_attempt"
    result = {"status": "running", "cache_restore_hit": os.environ.get("CAMPAIGN_RESTORE_HIT", ""),
              "scope": "Apple host linked fixture; iOS ARM64 library compile only; no app/signing/IPA",
              "protocol": {"order": "baseline A/C, warm A/A and C/C, cold action-cache A/A and C/C, paired independent mutations from restored baseline, alternating order; mutation builds bypass local action cache so disk-cache hit/miss is observable",
                           "flags": COMMON, "ios_flags": IOS, "cases": CASES,
                           "interpretation": "one paired observation per mutation; no statistical speed claim; compare action digests, hit flags and executed work, not aquery key alone"},
              "runs": []}
    output = EVIDENCE / "matrix.json"
    def save():
        write_json(output, result)
    save()
    used_bases = set()
    def shutdown(base):
        if base not in used_bases:
            return
        try:
            subprocess.run(start_args(base) + ["shutdown"], cwd=SOURCE, check=True, timeout=90)
        except (subprocess.SubprocessError, OSError) as exc:
            print(f"Warning: could not stop isolated Bazel server {base}: {exc}", flush=True)
        else:
            used_bases.remove(base)

    def trial(platform, variant, case, tag, fresh=False):
        folder = EVIDENCE / platform / variant / tag
        folder.mkdir(parents=True)
        apply_case(DIR, variant, case)
        (folder / "inputs.json").write_text(json.dumps({str(p.relative_to(DIR)): sha(p) for p in sorted(DIR.rglob("*")) if p.is_file()}, indent=2))
        base = SCRATCH / f"output-{platform}-{variant}"
        if fresh:
            base = SCRATCH / f"output-{platform}-{variant}-fresh"
        used_bases.add(base)
        cache = SCRATCH / "disk-cache" / platform / variant
        cache.mkdir(parents=True, exist_ok=True)
        startup = start_args(base)
        flags = COMMON + ([*IOS] if platform == "ios" else []) + [f"--disk_cache={cache}"]
        target = "direct_link" if variant == "A" else "separate_link"
        if platform == "ios":
            target = "Direct" if variant == "A" else "Separate"
        targets = [f"{PKG}:{target}", f"{PKG}:catalog"]
        expression = f"deps(set({' '.join(targets)}))"
        row = {"platform": platform, "variant": variant, "case": case, "tag": tag}
        result["runs"].append(row)
        save()
        # Configured graph and action keys are collected for every case including negative.
        row["cquery"] = invoke(startup + ["cquery", *flags, "--output=label", expression], folder / "cquery.txt", 0)
        row["aquery"] = invoke(startup + ["aquery", *flags, "--output=jsonproto", expression], folder / "aquery.json", 0)
        write_json(folder / "action-keys.json", action_key_rows(folder / "aquery.json"))
        log, profile, bep = (folder / name for name in ("spawn.zst", "profile.gz", "bep.jsonl"))
        actual_flags = flags + (["--nouse_action_cache"] if case in CASES else [])
        row["build"] = invoke(startup + ["build", *actual_flags, "--build_event_publish_all_actions",
                               f"--build_event_json_file={bep}", f"--execution_log_compact_file={log}",
                               f"--profile={profile}", *targets], folder / "build.log")
        save()
        if row["build"]["exit"] and case != "incompatible_api":
            print((folder / "build.log.err").read_text(errors="replace")[-6000:], flush=True)
            raise RuntimeError(f"{platform}/{variant}/{case} build failed")
        if log.exists():
            actions = read_actions(log)
            write_json(folder / "spawns.json", actions)
            row["fixture_spawns"] = [x for x in actions if (x["target"].lstrip("@").startswith(PKG + ":"))]
            row["spawn_summary"] = [{"mnemonic": k[0], "runner": k[1], "cache_hit": k[2], "count": n}
                                    for k, n in sorted(Counter((x["mnemonic"], x["runner"], x["cache_hit"]) for x in actions).items())]
        if profile.exists():
            row["critical_path_seconds"] = critical_path(folder)
        if case == "incompatible_api":
            assert row["build"]["exit"] != 0, "incompatible API unexpectedly compiled"
            diag = (folder / "build.log.err").read_text(errors="replace") + (folder / "build.log").read_text(errors="replace")
            assert "quantity" in diag and ("cannot find" in diag or "not in scope" in diag), "unrelated compiler failure"
            row["expected_negative_pass"] = True
        else:
            assert row["build"]["exit"] == 0, f"{platform}/{variant}/{case} build failed"
            assert log.exists() and profile.exists() and bep.exists(), "incomplete measurement evidence"
            # Builds are strictly serial. Refuse stale convenience links from any other output base.
            bin_dir = (SOURCE / "bazel-bin").resolve(strict=True) / FIXTURE
            if base.resolve() not in bin_dir.parents:
                raise RuntimeError(f"Unexpected bazel-bin for {base}: {bin_dir}")
            (folder / "bazel-bin.txt").write_text(str(bin_dir) + "\n")
            catalog = bin_dir / "catalog-copy.txt"
            actual_catalog = catalog.read_text()
            assert actual_catalog == ("en=Hi\nru=Привет\n" if case == "resource_only" else "en=Hello\nru=Привет\n")
            row["catalog_sha256"] = sha(catalog)
            if platform == "macos":
                binary = bin_dir / target
                row["binary_sha256"] = sha(binary)
                row["linked_run"] = invoke([binary], folder / "linked-output.txt", 0)
                actual = int((folder / "linked-output.txt").read_text().strip())
                assert actual == EXPECTED[case], (case, actual, EXPECTED[case])
                row["linked_result"] = actual
            else:
                row["execution"] = "not_run: device library compilation only"
            row["correctness_pass"] = True
        save()

    try:
        # Explicit ordinary stock native library compilation, no app target.
        apply_case(DIR, "A", "baseline")
        base = SCRATCH / "output-ios-native"
        used_bases.add(base)
        folder = EVIDENCE / "ios-native-signal"
        folder.mkdir()
        args = start_args(base)
        flags = COMMON + IOS + [f"--disk_cache={SCRATCH / 'disk-cache' / 'ios-native'}"]
        target = "//submodules/SSignalKit/SwiftSignalKit:SwiftSignalKit"
        row = {"target": target}
        result["native_library"] = row
        row["graph"] = invoke(args + ["cquery", *flags, "--output=label", f"deps({target})"], folder / "graph.txt", 0)
        row["build"] = invoke(args + ["build", *flags, f"--build_event_json_file={folder / 'bep.jsonl'}",
                                      f"--execution_log_compact_file={folder / 'spawn.zst'}",
                                      f"--profile={folder / 'profile.gz'}", target], folder / "build.log", 0)
        write_json(folder / "spawns.json", read_actions(folder / "spawn.zst"))
        shutdown(base)
        # Identical prewarmed Apple tools, no fixture actions in the seed.
        seed = SCRATCH / "disk-cache" / "ios-native"
        for platform in ("macos", "ios"):
            for variant in ("A", "C"):
                dest = SCRATCH / "disk-cache" / platform / variant
                if not dest.exists():
                    shutil.copytree(seed, dest)
        for platform in ("macos", "ios"):
            # Run initial A/A and C/C before any comparative mutation.
            for v in ("A", "C"):
                trial(platform, v, "baseline", "00-baseline")
                trial(platform, v, "aa", "01-aa")
                trial(platform, v, "disk_restore", "02-fresh-output-base", fresh=True)
                shutdown(SCRATCH / f"output-{platform}-{v}-fresh")
            for i, case in enumerate(CASES, 3):
                for v in (("A", "C") if i % 2 else ("C", "A")):
                    # Rebuild baseline in exact same original output base before each mutation.
                    trial(platform, v, "baseline", f"{i:02d}-reset")
                    trial(platform, v, case, f"{i:02d}-{case}")
            for v in ("A", "C"):
                shutdown(SCRATCH / f"output-{platform}-{v}")
        # Compare actual spawn identities (not the aquery action key alone).
        comparisons = []
        for platform in ("macos", "ios"):
            for case in CASES[:-1]:
                record = {"platform": platform, "case": case, "variants": {}}
                for variant in ("A", "C"):
                    changed = next(r for r in result["runs"] if r["platform"] == platform and r["variant"] == variant and r["case"] == case)
                    baseline = next(r for r in result["runs"] if r["platform"] == platform and r["variant"] == variant and r["tag"] == "02-fresh-output-base")
                    def ids(rows):
                        return {(r["target"], r["mnemonic"], r["digest"]) for r in rows if r["digest"]}
                    before, after = baseline["fixture_spawns"], changed["fixture_spawns"]
                    record["variants"][variant] = {
                        "baseline_spawn_identities": sorted(ids(before)),
                        "change_spawn_identities": sorted(ids(after)),
                        "observed_new_identities_vs_fresh_baseline": sorted(ids(after) - ids(before)),
                        "observed_non_cache_hit_spawns": sum(not x["cache_hit"] for x in after),
                        "observed_cache_hit_spawns": sum(x["cache_hit"] for x in after),
                        "wall_seconds": changed["build"]["seconds"],
                        "note": "Compare recorded spawn digests and explicit hit flags; absence of a record alone is not proof of reuse. Fresh baseline and mutation bypass local action-cache reuse."
                    }
                comparisons.append(record)
        write_json(EVIDENCE / "comparisons.json", comparisons)
        result["status"] = "controls_complete_review_required"
    except Exception as error:
        result["status"] = "failed_or_blocked"
        result["error"] = str(error)
        raise
    finally:
        result["official_tracked_diff"] = subprocess.check_output(["git", "diff", "--name-only"], cwd=SOURCE, text=True).splitlines()
        result["module_lock_after_sha256"] = sha(SOURCE / "MODULE.bazel.lock")
        save()
        for base in sorted(used_bases):
            shutdown(base)

if __name__ == "__main__":
    main()
