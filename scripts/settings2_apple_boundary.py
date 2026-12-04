"""Check a Swift interface boundary in the configured Telegram iOS release graph."""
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
BRIDGED = "JerkgramForwardPolicy.mayUseProtectedCopy(hideNames, ownsSource, channelRestricted, cached?.flags.contains(.copyProtectionEnabled))"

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

public enum JerkgramForwardPolicy {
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
    JerkgramForwardPolicy.mayUseProtectedCopy(hideNames, ownsSource, channelRestricted, cached)
}
public func sentinel() -> Int { JerkgramForwardPolicy.marker() }
public func boundaryType(_ value: BoundaryInput) -> Int { JerkgramForwardPolicy.boundaryValue(value) }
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


def install(source):
    directory = source / PACKAGE
    directory.mkdir()
    for name, content in (("BUILD", BUILD), ("exports.bzl", EXPORTS)):
        (directory / name).write_text(content)
    core = source / CORE
    core.write_text(replace(core.read_text(), '    module_name = "TelegramCore",',
                            '    module_name = "TelegramCore",\n    private_deps = [\n'
                            f'        "//{PACKAGE}:policy",\n        "//{PACKAGE}:consumer",\n    ],'))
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
    measured_graph(source, output, directory, temporary)
    print(f"Apple Swift boundary passed, {count} analyzed Swift actions stable across ordinal change.")


if __name__ == "__main__":
    main()
