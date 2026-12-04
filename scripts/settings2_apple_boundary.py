"""Check a Swift interface boundary in the configured Telegram iOS release graph."""
from functools import cache
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import time

from settings2_compact_log import swift_actions
from settings2_phase1 import APP, release_flags, verify_public_source
from settings2_swift_experiment import ASPECT_PATH, install_aspect, startup
from settings2_version_boundary import IDENTITY, runtime_identity, test_apple_runtime


PACKAGE = "submodules/JerkgramForwardBoundary"
PRODUCER = f"//{PACKAGE}:provider"
CONSUMER = f"//{PACKAGE}:consumer"
CORE = Path("submodules/TelegramCore/BUILD")
ENQUEUE = CORE.parent / "Sources/PendingMessages/EnqueueMessage.swift"
PREDICATE = "!hideNames || (ownsSource && !channelRestricted && cached?.flags.contains(.copyProtectionEnabled) != true)"
BRIDGED = "ForwardCopyDecision.mayUseProtectedCopy(hideNames, ownsSource, channelRestricted, cached?.flags.contains(.copyProtectionEnabled))"

EXPORTS = '''load("@build_bazel_rules_swift//swift:providers.bzl", "SwiftInfo")
load("@rules_cc//cc/common:cc_info.bzl", "CcInfo")

def _parts(ctx):
    producer = ctx.attr.producer
    [module] = producer[SwiftInfo].direct_modules
    archives = [lib.static_library for item in producer[CcInfo].linking_context.linker_inputs.to_list()
                if item.owner == producer.label for lib in item.libraries if lib.static_library]
    if not module.swift.swiftinterface or len(archives) != 1:
        fail("Expected one Swift interface and static archive")
    return [OutputGroupInfo(interface = depset([module.swift.swiftinterface]), archive = depset(archives))]

parts = rule(implementation = _parts, attrs = {"producer": attr.label(providers = [SwiftInfo, CcInfo])})
'''

BUILD = '''load("@build_bazel_rules_swift//swift:swift_import.bzl", "swift_import")
load("@build_bazel_rules_swift//swift:swift_library.bzl", "swift_library")
load(":exports.bzl", "parts")

swift_library(
    name = "shape",
    srcs = ["Shape.swift"],
    module_name = "JerkgramBoundaryShape",
    features = ["swift.enable_library_evolution", "swift.emit_swiftinterface"],
)
swift_library(
    name = "provider",
    srcs = ["Policy.swift"],
    deps = [":shape"],
    module_name = "JerkgramForwardPolicy",
    features = ["swift.enable_library_evolution", "swift.emit_swiftinterface"],
)
parts(name = "parts", producer = ":provider")
filegroup(name = "interface", srcs = [":parts"], output_group = "interface")
filegroup(name = "archive", srcs = [":parts"], output_group = "archive")
swift_import(
    name = "policy",
    archives = [":archive"],
    deps = [":shape"],
    module_name = "JerkgramForwardPolicy",
    swiftinterface = ":interface",
    visibility = ["//submodules/TelegramCore:__pkg__"],
)
swift_library(
    name = "consumer",
    srcs = ["Consumer.swift"],
    deps = [":policy", ":shape"],
    visibility = ["//submodules/TelegramCore:__pkg__"],
)
'''

POLICY = '''public import JerkgramBoundaryShape

public enum ForwardCopyDecision {
    public static func mayUseProtectedCopy(_ hideNames: Bool, _ ownsSource: Bool, _ channelRestricted: Bool,
                                           _ copyProtectionEnabled: Bool?) -> Bool {
        return !hideNames || (ownsSource && !channelRestricted && copyProtectionEnabled != true)
    }
    @inlinable public static func marker() -> Int { 193 }
    public static func boundaryValue(_ value: BoundaryInput) -> Int { value.ordinal }
}
'''

CONSUMER_TEXT = '''import JerkgramForwardPolicy
import JerkgramBoundaryShape

public func decision(_ hideNames: Bool, _ ownsSource: Bool, _ channelRestricted: Bool, _ cached: Bool?) -> Bool {
    ForwardCopyDecision.mayUseProtectedCopy(hideNames, ownsSource, channelRestricted, cached)
}
public func sentinel() -> Int { ForwardCopyDecision.marker() }
public func boundaryType(_ value: BoundaryInput) -> Int { ForwardCopyDecision.boundaryValue(value) }
'''

SHAPE = '''public struct BoundaryInput {
    public let ordinal: Int
    public init(_ ordinal: Int) { self.ordinal = ordinal }
}
'''


def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Expected exactly one anchor: {before!r}")
    return text.replace(before, after)


def install(source, *, controls=True):
    directory = source / PACKAGE
    directory.mkdir()
    build = BUILD
    if not controls:
        start = build.index('swift_library(\n    name = "shape",')
        end = build.index('swift_library(\n    name = "provider",')
        build = build[:start] + build[end:]
        build = build[:build.index('swift_library(\n    name = "consumer",')].replace('    deps = [":shape"],\n', '')
        lines = POLICY.splitlines()
        policy = "\n".join(line for line in lines if not line.startswith("public import ")
                           and "boundaryValue(" not in line and "@inlinable" not in line)
        (directory / "Policy.swift").write_text(policy.strip() + "\n")
    for name, content in (("BUILD", build), ("exports.bzl", EXPORTS)):
        (directory / name).write_text(content)
    core = source / CORE
    text = core.read_text()
    if controls:
        text = replace(text, '    module_name = "TelegramCore",',
                       f'    module_name = "TelegramCore",\n    private_deps = ["//{PACKAGE}:consumer"],')
    # Swift serializes the internal import of the policy in this non-resilient
    # module. Propagate its interface module to the downstream compiler actions.
    first_dependency = '    deps = [\n        "//submodules/TelegramCore/SyncCore:LeanSyncCoreC",'
    core.write_text(replace(text, first_dependency,
                            f'    deps = [\n        "//{PACKAGE}:policy",\n'
                            + first_dependency.removeprefix('    deps = [\n')))
    enqueue = source / ENQUEUE
    text = enqueue.read_text()
    text = replace(text, "import Foundation\n", "import Foundation\ninternal import JerkgramForwardPolicy\n")
    enqueue.write_text(replace(text, PREDICATE, BRIDGED))
    return directory


def run(source, outfile, command, flags, *args, timeout=720, output_base=None):
    with outfile.open("w") as output:
        subprocess.run([*startup(output_base), command, *flags, *args], cwd=source,
                       check=True, stdout=output, stderr=None, timeout=timeout)


def flags_for_number(number):
    return [f"--define=buildNumber={number}" if flag.startswith("--define=buildNumber=") else flag
            for flag in release_flags()]


def graph_actions(source, output):
    parsed = {}
    for number in (193, 194):
        path = output / f"aquery-{number}.json"
        run(source, path, "aquery", flags_for_number(number),
            "--output=jsonproto", "--include_artifacts=false", "--include_commandline=false",
            f'mnemonic("SwiftCompile", deps({APP}))')
        data = json.loads(path.read_text())
        labels = {target["id"]: target["label"] for target in data["targets"]}
        rows = sorted((labels[action["targetId"]], action["actionKey"]) for action in data["actions"])
        if len(rows) < 600:
            raise RuntimeError(f"Incomplete configured release Swift graph for Build {number}: {len(rows)}")
        parsed[number] = rows
        plist_target = "//Telegram:BuildNumberInfoPlist"
        run(source, output / f"plist-{number}.log", "build", flags_for_number(number), plist_target)
        path = source / "bazel-bin/Telegram/BuildNumberInfoPlist.plist"
        if plistlib.loads(path.read_bytes()).get("CFBundleVersion") != str(number):
            raise RuntimeError(f"Incorrect emitted plist for {number}")
        (output / f"BuildNumber-{number}.plist").write_bytes(path.read_bytes())
    if parsed[193] != parsed[194]:
        raise RuntimeError("Build number changed analyzed Swift action keys")
    return len(parsed[193])


def graph_coverage(graph):
    fragments = {item["id"]: item for item in graph["pathFragments"]}
    groups = {item["id"]: item for item in graph["depSetOfFiles"]}
    targets = {item["id"]: item["label"].removeprefix("@@") for item in graph["targets"]}
    suffixes = {
        "core": "/TelegramCore.swiftmodule",
        "interface": "/JerkgramForwardBoundary/policy_outs/JerkgramForwardPolicy.swiftmodule",
        "implementation": "/JerkgramForwardBoundary/JerkgramForwardPolicy.swiftmodule",
        "archive": "/JerkgramForwardBoundary/libprovider.a",
    }

    @cache
    def path(fragment):
        item = fragments[fragment]
        parent = item.get("parentId")
        return f'{path(parent)}/{item["label"]}' if parent else item["label"]

    # Keep only artifacts relevant to the check. Bazel shares most input
    # depsets between actions, so each depset is reduced just once.
    matching = {}
    for artifact in graph["artifacts"]:
        filename = fragments[artifact["pathFragmentId"]]["label"]
        if filename in ("TelegramCore.swiftmodule", "JerkgramForwardPolicy.swiftmodule", "libprovider.a"):
            full_path = path(artifact["pathFragmentId"])
            for name, suffix in suffixes.items():
                if full_path.endswith(suffix):
                    matching[artifact["id"]] = name

    @cache
    def matched_depset(group_id):
        group = groups[group_id]
        matches = {matching[item] for item in group.get("directArtifactIds", []) if item in matching}
        for child in group.get("transitiveDepSetIds", []):
            matches.update(matched_depset(child))
        return frozenset(matches)

    results = {name: [] for name in ("consumers", "with_interface", "implementation_module",
                                      "linking", "missing_interface")}
    for action in graph["actions"]:
        inputs = set().union(*(matched_depset(group) for group in action.get("inputDepSetIds", [])))
        row = {"target": targets[action["targetId"]], "key": action["actionKey"],
               "inputs": sorted(inputs)}
        if action["mnemonic"] == "SwiftCompile":
            if "core" in inputs:
                results["consumers"].append(row)
                key = "with_interface" if "interface" in inputs else "missing_interface"
                results[key].append(row)
            if "implementation" in inputs:
                results["implementation_module"].append(row)
        elif "archive" in inputs:
            results["linking"].append(row)
    return results


def boundary_consumers(source, output):
    """Verify compiler and linker inputs throughout the device release closure."""
    output.mkdir()
    graph = output / "configured-actions.json"
    expression = f'mnemonic("^(SwiftCompile|ObjcLink|CppLink)$", deps({APP}))'
    run(source, graph, "aquery", release_flags(), "--output=jsonproto",
        "--include_artifacts=true", "--include_commandline=false", expression)
    results = graph_coverage(json.loads(graph.read_text()))
    (output / "coverage.json").write_text(json.dumps(results, indent=2) + "\n")
    graph.unlink()
    if (len(results["consumers"]) < 500
            or not any(row["target"] == "//submodules/WidgetItemsUtils:WidgetItemsUtils"
                       for row in results["consumers"])
            or results["missing_interface"] or results["implementation_module"] or not results["linking"]):
        counts = {name: len(rows) for name, rows in results.items()}
        raise RuntimeError(f"The stable policy module or its archive is wired incorrectly: {counts}")
    print(f"Verified stable interface visibility for {len(results['consumers'])} TelegramCore compile consumers")


def case_text(variant):
    provider, consumer, shape = POLICY, CONSUMER_TEXT, SHAPE
    if variant == "body":
        provider = provider.replace("!channelRestricted", "channelRestricted")
    elif variant == "inline":
        provider = provider.replace("{ 193 }", "{ 194 }")
    elif variant == "api":
        provider = provider.replace("boundaryValue", "boundaryOrdinal")
        consumer = consumer.replace("boundaryValue", "boundaryOrdinal")
    elif variant == "type":
        provider = provider.replace("_ value: BoundaryInput", "_ value: Int").replace("value.ordinal", "value")
        consumer = consumer.replace("boundaryValue(value)", "boundaryValue(value.ordinal)")
    elif variant == "dependency":
        shape = shape.replace("    public let ordinal", "    public static let revision = 1\n    public let ordinal")
    return dict(zip(("Policy.swift", "Consumer.swift", "Shape.swift"), (provider, consumer, shape)))


def apple_relink(output):
    output.mkdir()
    scratch = output / "objects"
    scratch.mkdir()
    sdk = subprocess.check_output(["xcrun", "--sdk", "macosx", "--show-sdk-path"], text=True).strip()
    swift = ["xcrun", "swiftc"]
    native = [*swift, "-sdk", sdk, "-swift-version", "5", "-O", "-whole-module-optimization"]
    main = """import JerkgramBoundaryShape
print(sentinel())
print(boundaryType(BoundaryInput(7)))
for hide in [false, true] {
    for owner in [false, true] {
        for restricted in [false, true] {
            for cached: Bool? in [nil, false, true] {
                print(decision(hide, owner, restricted, cached) ? 1 : 0)
            }
        }
    }
}
"""
    (scratch / "main.swift").write_text(main)

    def execute(args, logfile, error_pattern=None):
        with (output / logfile).open("w") as stream:
            result = subprocess.run(args, cwd=scratch, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            stream.write(result.stdout)
        if error_pattern is None:
            if result.returncode:
                raise RuntimeError(f"Swift relink step failed in {logfile}:\n{result.stdout}")
        elif result.returncode == 0 or not any(pattern in result.stdout for pattern in error_pattern):
            raise RuntimeError(f"Unexpected success or error in {logfile}: {result.stdout}")
        return result.stdout

    for variant in ("base", "body", "inline", "api", "type"):
        for filename, content in case_text(variant).items():
            (scratch / filename).write_text(content)
        if variant == "base":
            execute([*native, "-enable-library-evolution", "-parse-as-library", "-module-name", "JerkgramBoundaryShape",
                     "-emit-object", "-emit-module", "Shape.swift", "-o", "Shape.o"], "shape.log")
        execute([*native, "-enable-library-evolution", "-parse-as-library", "-module-name", "JerkgramForwardPolicy",
                 "-emit-module", "-emit-module-path", "provider.swiftmodule",
                 "-emit-object", "-emit-module-interface-path", "JerkgramForwardPolicy.swiftinterface",
                 "-I", ".", "Policy.swift", "-o", "Policy.o"], f"{variant}-provider.log")
        execute([*swift, "-frontend", "-sdk", sdk, "-compile-module-from-interface", "-module-name", "JerkgramForwardPolicy",
                 "-I", ".", "JerkgramForwardPolicy.swiftinterface", "-o", "JerkgramForwardPolicy.swiftmodule"],
                f"{variant}-interface.log")
        if variant == "base":
            execute([*native, "-I", ".", "-emit-object", "main.swift", "Consumer.swift", "-o", "baseline.o"], "baseline-consumer.log")
        if variant in ("api", "type"):
            execute(["xcrun", "swiftc", "baseline.o", "Policy.o", "Shape.o", "-o", "stale"],
                    f"{variant}-rejected-link.log", ("Undefined symbols", "undefined symbol", "undefined reference"))
        else:
            execute(["xcrun", "swiftc", "baseline.o", "Policy.o", "Shape.o", "-o", "relinked"], f"{variant}-link.log")
            actual = execute(["./relinked"], f"{variant}-runtime.log").splitlines()
            expected = ["193", "7"] + [
                "1" if (not hide or (owner and restricted == (variant == "body") and cached is not True)) else "0"
                for hide in (False, True) for owner in (False, True) for restricted in (False, True)
                for cached in (None, False, True)]
            if actual != expected:
                raise RuntimeError(f"Stale behavior after {variant} relink")
        if variant != "base":
            execute([*native, "-I", ".", "main.swift", "Consumer.swift", "Policy.o", "Shape.o", "-o", "fresh"],
                    f"{variant}-fresh.log")
            actual = execute(["./fresh"], f"{variant}-fresh-runtime.log").splitlines()
            expected = ["194" if variant == "inline" else "193", "7"] + [
                "1" if (not hide or (owner and restricted == (variant == "body") and cached is not True)) else "0"
                for hide in (False, True) for owner in (False, True) for restricted in (False, True)
                for cached in (None, False, True)]
            if actual != expected:
                raise RuntimeError(f"Wrong fresh behavior after {variant}")


def measured_graph(source, output, directory, temporary):
    install_aspect(source, [CONSUMER, PRODUCER])
    disk = temporary / "ac-cas"
    result = {}
    for variant in ("base", "body", "inline", "api", "type", "dependency"):
        variant_dir = output / variant
        variant_dir.mkdir()
        for name, text in case_text(variant).items():
            (directory / name).write_text(text)
        base = temporary / ("output-" + variant)
        log = variant_dir / "spawn.zst"
        start = time.monotonic()
        try:
            run(source, variant_dir / "build.log", "build", release_flags(), f"--disk_cache={disk}",
                "--remote_cache=", "--remote_executor=", "--nokeep_going", "--nouse_action_cache", "--jobs=3",
                f"--aspects=//{ASPECT_PATH}:probe.bzl%probe", "--output_groups=jg_swift_probe",
                f"--execution_log_compact_file={log}", f"--profile={variant_dir / 'profile.gz'}", APP,
                output_base=base)
            rows = swift_actions(log, [PRODUCER, CONSUMER])
        finally:
            subprocess.run([*startup(base), "shutdown"], cwd=source, check=False, timeout=60)
        result[variant] = dict(seconds=time.monotonic() - start, actions=rows)
        (output / "matrix.json").write_text(json.dumps(result, indent=2) + "\n")
    base, body = (result[variant]["actions"] for variant in ("base", "body"))
    if (base[CONSUMER]["digest"] != body[CONSUMER]["digest"] or not body[CONSUMER]["hit"]
            or base[CONSUMER]["outputs"] != body[CONSUMER]["outputs"]
            or base[PRODUCER]["digest"] == body[PRODUCER]["digest"] or body[PRODUCER]["hit"]):
        raise RuntimeError("Implementation-only edit did not preserve the consumer")
    for variant in ("inline", "api", "type", "dependency"):
        consumer = result[variant]["actions"][CONSUMER]
        if consumer["hit"] or consumer["digest"] == base[CONSUMER]["digest"]:
            raise RuntimeError(f"Stale Swift consumer after {variant}")


def main():
    source, output = (Path(item).resolve() for item in sys.argv[1:])
    verify_public_source(source)
    temporary = Path(os.environ["RUNNER_TEMP"]) / "apple-jg-boundary"
    temporary.mkdir()
    test_apple_runtime(source, output / "identity")
    path = source / IDENTITY
    path.write_text(runtime_identity(path.read_text()))
    count = graph_actions(source, output)
    (output / "ordinal.json").write_text(json.dumps(dict(analyzed_swift_actions=count, build_numbers=[193, 194])))
    directory = install(source)
    for name, text in case_text("base").items():
        (directory / name).write_text(text)
    boundary_consumers(source, output / "release-graph")
    measured_graph(source, output, directory, temporary)
    print(f"Apple Swift boundary passed, {count} analyzed Swift actions stable across ordinal change.")


if __name__ == "__main__":
    main()
