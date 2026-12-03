"""Measure Settings 2 release actions on the configured iOS application graph."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from probe_settings2_swift_module import ASPECT
from settings2_compact_log import swift_actions
from settings2_phase1 import APP, ROOT, compile_app, release_flags

SETTINGS = "//submodules/SettingsUI:SettingsUI"
TELEGRAM = "//submodules/TelegramUI:TelegramUI"
STORAGE = "//submodules/JerkgramStorageMeasurement:JerkgramStorageMeasurement"
OWNER = Path("submodules/SettingsUI/Sources/Jerkgram/JerkgramLocalStorageMeasurement.swift")
CALLERS = [OWNER.with_name(name) for name in
           ("JerkgramDataAndBackupController.swift", "JerkgramStorageSettingsHeaderItem.swift")]
MODULE_DIR = Path("submodules/JerkgramStorageMeasurement")
MODULE_FILE = MODULE_DIR / OWNER.name
OLD_TELEGRAM_ACTION = "b70319c77bf94fa06a30e2f559d3c9adfd0509c6dcbe34d381ea68aca249d32d"
ASPECT_PATH = Path("build-input/jg_swift_experiment")
RESULT = ROOT / "artifacts/phase1/swift-experiment"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def replace(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"Expected exactly one occurrence of {old!r}")
    return text.replace(old, new)


def startup(output_base):
    flags = ["bazelisk", "--nosystem_rc", "--nohome_rc"]
    if output_base is not None:
        flags.append(f"--output_base={output_base}")
    return flags


def bazel(source, command, *args, output_base=None, **kwargs):
    subprocess.run([*startup(output_base), command, *release_flags(), *args],
                   cwd=source, check=True, **kwargs)


def shutdown(source, output_base=None):
    subprocess.run([*startup(output_base), "shutdown"], cwd=source, check=True)


def install_aspect(source, targets):
    aspect = source / ASPECT_PATH
    aspect.mkdir(exist_ok=True)
    (aspect / "BUILD.bazel").touch()
    mapping = {(label.split(":")[0][2:], label.split(":")[1]): True for label in targets}
    names = repr(mapping)
    start, end = ASPECT.index("    package ="), ASPECT.index("    children =")
    selection = (
        f"    if (ctx.label.package, ctx.label.name) in {names}:\n"
        '        direct = [file for file in target[DefaultInfo].files.to_list()\n'
        '                  if file.extension in ("swiftmodule", "a")]\n'
    )
    (aspect / "probe.bzl").write_text(ASPECT[:start] + selection + ASPECT[end:])


def run_actions(source, disk, variant, targets, *, output_base=None):
    output = RESULT / variant
    output.mkdir()
    install_aspect(source, targets)
    log = output / "spawn.zst"
    start = time.monotonic()
    bazel(source, "build", f"--disk_cache={disk}", "--remote_cache=", "--remote_executor=",
          "--experimental_remote_downloader=", "--bes_backend=", "--remote_verify_downloads",
          "--noremote_upload_local_results", "--nouse_action_cache", "--nokeep_going",
          "--aspects=//build-input/jg_swift_experiment:probe.bzl%probe",
          "--output_groups=jg_swift_probe", f"--profile={output / 'profile.gz'}",
          "--experimental_profile_additional_tasks=worker_execution",
          "--experimental_profile_additional_tasks=worker_setup",
          f"--execution_log_compact_file={log}",
          f"--build_event_json_file={output / 'events.json'}", APP, timeout=1800, output_base=output_base)
    wall = time.monotonic() - start
    actions = swift_actions(log, targets)
    write_json(output / "actions.json", {"wall_seconds": wall, "actions": actions})
    return actions


def fix_account_paths(producer):
    producer = replace(producer,
                       "func files(_ directory: URL, add: (URL, Int64) -> Void)",
                       "func files(_ directory: URL, relativeToRoot: Bool = false, add: (URL, Int64, Substring) -> Void)")
    producer = replace(producer,
                       '''            guard isDirectory.boolValue,
                  let enumeration = manager.enumerator(
                    at: directory,''',
                       '''            guard isDirectory.boolValue else { result.incomplete = true; return }
            let root: URL
            if relativeToRoot {
                // Preserve the leaf symlink rejection above. Resolve ancestor aliases once
                // and use the same path spelling for enumeration and classification.
                guard let resolved = directory.withUnsafeFileSystemRepresentation({ path in
                    path.flatMap { realpath($0, nil) }
                }) else { result.incomplete = true; return }
                defer { free(resolved) }
                root = URL(fileURLWithFileSystemRepresentation: resolved, isDirectory: true, relativeTo: nil)
            } else {
                root = directory
            }
            let rootPath = relativeToRoot ? root.path : ""
            let prefix = rootPath.hasSuffix("/") ? rootPath : rootPath + "/"
            let prefixLength = prefix.count
            guard let enumeration = manager.enumerator(
                    at: root,''')
    producer = replace(producer, "                    add(url, Int64(max(0, values.fileSize ?? 0)))",
                       '''                    let bytes = Int64(max(0, values.fileSize ?? 0))
                    if relativeToRoot {
                        let path = url.path
                        guard path.hasPrefix(prefix) else { result.incomplete = true; continue }
                        add(url, bytes, path.dropFirst(prefixLength))
                    } else {
                        add(url, bytes, "")
                    }''')
    producer = replace(producer, '''        files(accountDirectory) { url, bytes in
            let relative = String(url.path.dropFirst(accountDirectory.path.count + 1))''',
                       '''        files(accountDirectory, relativeToRoot: true) { url, bytes, relative in''')
    producer = replace(producer, "files(mediaDirectory) { _, bytes in", "files(mediaDirectory) { _, bytes, _ in")
    return replace(producer, "files(profileDirectory) { url, bytes in", "files(profileDirectory) { url, bytes, _ in")


def storage_sources(original):
    start, split = original.index("struct JerkgramLocalStorageMeasurement"), original.index("// One operation per account")
    producer = original[:split].rstrip() + "\n"
    lease = original[:start] + original[split:]
    producer = fix_account_paths(producer)
    producer = replace(producer, "struct JerkgramLocalStorageMeasurement:",
                       "public struct JerkgramLocalStorageMeasurement:")
    producer, fields = re.subn(r"^    var (\w+: Int64 = 0|incomplete = false)$",
                               r"    public private(set) var \1", producer, flags=re.M)
    if fields != 8:
        raise RuntimeError("Storage result fields changed")
    producer = replace(producer, "    static func measure(", "    public static func measure(")
    baseline = replace(producer, "    public static func measure(",
                       "    @export(interface)\n    public static func measure(")
    query = "[.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey]"
    edit = replace(baseline, "        var result = Self()",
                   f"        let resourceKeys: Set<URLResourceKey> = {query}\n        var result = Self()")
    edit = replace(edit, f"url.resourceValues(forKeys: {query})", "url.resourceValues(forKeys: resourceKeys)")
    negative = replace(baseline, "profileDirectory: URL) -> Self",
                       "profileDirectory: URL, probeContractVersion: UInt8 = 0) -> Self")
    return producer, baseline, edit, negative, lease


@contextmanager
def storage_overlay(source):
    build = source / "submodules/SettingsUI/BUILD"
    originals = {path: path.read_text() for path in [source / OWNER, build, *(source / p for p in CALLERS)]}
    plain, baseline, edit, negative, lease = storage_sources(originals[source / OWNER])
    module = source / MODULE_DIR
    module.mkdir()
    try:
        (source / OWNER).write_text(lease)
        (module / "BUILD").write_text('''load("@build_bazel_rules_swift//swift:swift.bzl", "swift_library")

swift_library(
    name = "JerkgramStorageMeasurement",
    srcs = ["JerkgramLocalStorageMeasurement.swift"],
    copts = ["-warnings-as-errors"],
    visibility = ["//submodules/SettingsUI:__pkg__"],
)
''')
        build_text = originals[build]
        first, rest = build_text.split('    deps = [\n', 1)
        if '    name = "SettingsUI",' not in first:
            raise RuntimeError("Unexpected SettingsUI Swift library")
        build.write_text(first + f'    deps = [\n        "{STORAGE}",\n' + rest)
        for relative in CALLERS:
            caller = source / relative
            caller.write_text("import JerkgramStorageMeasurement\n" + originals[caller])
        (source / MODULE_FILE).write_text(baseline)
        yield plain, baseline, edit, negative
    finally:
        for path, text in originals.items():
            path.write_text(text)
        shutil.rmtree(module)


def product_hash(action, suffix):
    values = [digest for path, digest in action["outputs"].items() if path.endswith(suffix)]
    if len(values) != 1 or not values[0]:
        raise RuntimeError(f"Expected one output matching {suffix}")
    return values[0]


def check_storage(baseline, edit, negative):
    producer = baseline[STORAGE]
    update = edit[STORAGE]
    incompatible = negative[STORAGE]
    module = "/JerkgramStorageMeasurement.swiftmodule"
    old_hash = product_hash(producer, module)
    changed_hash = product_hash(incompatible, module)
    checks = {
        "no_cached_producer_variants": not any(row["hit"] for row in (producer, update, incompatible)),
        "distinct_baseline_edit_producer_keys": producer["digest"] != update["digest"],
        "stable_module": product_hash(update, module) == old_hash,
        "changed_object": product_hash(producer, ".o") != product_hash(update, ".o"),
        "contract_module_changed": changed_hash != old_hash,
        "contract_settings_action_changed": negative[SETTINGS]["digest"] != baseline[SETTINGS]["digest"]
                                            and not negative[SETTINGS]["hit"],
        "contract_caller_object_changed": product_hash(negative[SETTINGS], "JerkgramDataAndBackupController.swift.o")
                                          != product_hash(baseline[SETTINGS], "JerkgramDataAndBackupController.swift.o"),
    }
    for consumer in (SETTINGS, TELEGRAM):
        before, after = baseline[consumer], edit[consumer]
        checks[f"{consumer} sees storage module"] = any(
            path.endswith(module) and digest == old_hash for path, digest in before["swiftmodule_inputs"].items())
        checks[f"{consumer} reuses action"] = (
            before["digest"] == after["digest"] and after["hit"] and before["outputs"] == after["outputs"])
    write_json(RESULT / "storage-gates.json", checks)
    if not all(checks.values()):
        raise RuntimeError(f"Storage experiment failed: {[key for key, passed in checks.items() if not passed]}")


def storage(source, disk):
    with storage_overlay(source) as (plain, baseline_source, edit_source, negative_source):
        module = source / MODULE_FILE
        from settings2_storage_benchmark import benchmark
        benchmark(RESULT / "native", plain, baseline_source, edit_source)
        settings_only = {STORAGE, SETTINGS}
        all_targets = settings_only | {TELEGRAM}
        with (RESULT / "storage-configured-path.txt").open("w") as stream:
            bazel(source, "cquery", "--output=label", f"somepath({APP}, {STORAGE})", stdout=stream)
        opts = compiler_flags(source, RESULT / "storage-producer.aquery.json", STORAGE)
        if not {"-O", "-whole-module-optimization"} <= set(opts) or "-disable-cmo" in opts:
            raise RuntimeError("Storage library must keep optimized release Swift settings")
        baseline = run_actions(source, disk, "storage-baseline", all_targets)
        shutdown(source)
        # Negative results live in a separate snapshot. The positive edit reads
        # only the original release seed and successful baseline actions.
        negative_cache = disk.with_name("settings2-negative-storage-cache")
        subprocess.run(["cp", "-cR", str(disk), str(negative_cache)], check=True)
        try:
            module.write_text(negative_source)
            negative = run_actions(source, negative_cache, "storage-contract", settings_only)
        finally:
            shutdown(source)
            shutil.rmtree(negative_cache)

        started = datetime.now(timezone.utc).isoformat()
        write_json(RESULT / "iteration.json", {"edit_started_utc": started})
        module.write_text(edit_source)
        edit = run_actions(source, disk, "storage-edit", all_targets)
        check_storage(baseline, edit, negative)
        # The normal release adapter runs configured compatibility coverage and
        # emits the standard RAW. Signing and final packaging are separate jobs.
        if compile_app(source):
            raise RuntimeError("Full IPA compilation failed after storage gates passed")


def compiler_flags(source, destination, target=TELEGRAM, *, output_base=None):
    expr = f'mnemonic("SwiftCompile", filter("{target}$", deps({APP})))'
    with destination.open("w") as stream:
        bazel(source, "aquery", "--output=jsonproto", "--include_param_files", "--noinclude_artifacts",
              expr, stdout=stream, output_base=output_base)
    actions = json.loads(destination.read_text())["actions"]
    if len(actions) != 1:
        raise RuntimeError(f"Expected one configured Swift action for {target}")
    action = actions[0]
    return action["arguments"] + [arg for params in action.get("paramFiles", []) for arg in params["arguments"]]


def split_thread_settings(args):
    opts, threads = [], []
    it = iter(args)
    for arg in it:
        if arg == "-num-threads":
            threads.append(next(it))
        else:
            opts.append(arg)
    return opts, threads


def telegram_ui_threads(before, count):
    anchor = '    name = "TelegramUI",'
    left, library = before.split(anchor, 1)
    copts = '    copts = [\n        "-warnings-as-errors",'
    if not library.startswith('\n    module_name = "TelegramUI",') or copts not in library:
        raise RuntimeError("Unexpected TelegramUI copts")
    return left + anchor + library.replace(copts, copts + f'\n        "-num-threads", "{count}",', 1)


def snapshot(source, destination):
    subprocess.run(["cp", "-cR", str(source), str(destination)], check=True)


def threads(source, disk):
    cpu = int(subprocess.check_output(["sysctl", "-n", "hw.logicalcpu"], text=True))
    if cpu != 3:
        raise RuntimeError(f"Expected 3 vCPU, got {cpu}")
    build = source / "submodules/TelegramUI/BUILD"
    before = build.read_text()
    actions = {}
    try:
        with tempfile.TemporaryDirectory(prefix="settings2-threads-") as directory:
            root = Path(directory)
            output_base, seed, trial_cache = (root / name for name in ("output", "output-seed", "disk"))
            original = compiler_flags(source, RESULT / "threads-reference.aquery.json", output_base=output_base)
            plain, count = split_thread_settings(original)
            if count != ["12"] or not {"-O", "-whole-module-optimization"} <= set(plain):
                raise RuntimeError(f"Unexpected production Swift thread or optimization flags: {count}")
            reference = int(count[0])
            candidate = min(cpu, reference)
            # This seed has performed analysis but has never started a compiler worker.
            shutdown(source, output_base)
            output_base.rename(seed)
            for value in (candidate, reference):
                snapshot(seed, output_base)
                snapshot(disk, trial_cache)
                try:
                    (trial_cache / "ac" / OLD_TELEGRAM_ACTION[:2] / OLD_TELEGRAM_ACTION).unlink()
                    build.write_text(before if value == reference else telegram_ui_threads(before, value))
                    variant = f"threads-{value}"
                    flags = compiler_flags(source, RESULT / f"{variant}.aquery.json", output_base=output_base)
                    opts, found = split_thread_settings(flags)
                    if opts != plain or not found or found[-1] != str(value):
                        raise RuntimeError(f"Unexpected arguments or effective thread count: {found}")
                    actions[value] = run_actions(source, trial_cache, variant, {TELEGRAM},
                                                 output_base=output_base)[TELEGRAM]
                finally:
                    shutdown(source, output_base)
                    shutil.rmtree(output_base)
                    shutil.rmtree(trial_cache)
    finally:
        build.write_text(before)
    three, twelve = actions[candidate], actions[reference]
    same = twelve["outputs"] == three["outputs"]
    result = {"cpu": cpu, "order": [candidate, reference], "12": twelve, "3": three,
              "same_outputs": same, "candidate_worker_faster": three["seconds"] < twelve["seconds"]}
    write_json(RESULT / "threads-comparison.json", result)
    if any(row["hit"] or row["runner"] != "worker" for row in (twelve, three)):
        raise RuntimeError("Both thread variants must execute the Swift worker")
    if twelve["digest"] != OLD_TELEGRAM_ACTION:
        raise RuntimeError("The reference must reexecute the original known release action")
    if twelve["swiftmodule_inputs"] != three["swiftmodule_inputs"] or not same:
        raise RuntimeError("Thread variants disagreed on Swift inputs or outputs")
    if three["seconds"] < twelve["seconds"]:
        write_json(RESULT / "adaptive-thread-candidate.json", {
            "scope": TELEGRAM, "runner_logical_cpu": cpu, "existing_default": reference,
            "candidate_threads": candidate, "worker_seconds": three["seconds"],
            "reference_worker_seconds": twelve["seconds"], "release_defaults_changed": False,
        })


if __name__ == "__main__":
    mode, location = sys.argv[1:]
    RESULT.mkdir(parents=True, exist_ok=True)
    disk = Path(os.environ["SETTINGS2_RELEASE_CACHE"])
    if not (disk / "ac").is_dir():
        raise RuntimeError("Restore the pinned release cache before running this experiment")
    try:
        {"storage": storage, "threads": threads}[mode](Path(location).resolve(), disk)
    finally:
        generated = Path(location).resolve() / ASPECT_PATH
        if generated.exists():
            shutil.rmtree(generated)
