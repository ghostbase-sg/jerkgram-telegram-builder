"""Measure separate Swift module emission in the real Settings 2 release graph."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from settings2_phase1 import APP, ROOT, release_flags

BASELINE = "f5c6f0654f15b237757bafbbb8d4f69e57856da6"
EDIT = "adc97e40fe55de208d9f5d4228cb2ac62b35d1c0"
PRODUCER = "submodules/TelegramPresentationData"
CONSUMER = "submodules/TelegramUI/Components/Chat/ChatInputAccessoryPanel"
STRINGS = f"{PRODUCER}/Sources/JerkgramStrings.swift"
CONFIG = "ios_arm64-opt-ios-arm64-min15.0-ST-4fc4d341170e"
OPTIMIZATION_FLAGS = {
    "-O", "-Osize", "-Onone", "-Ounchecked", "-whole-module-optimization",
    "-wmo", "-force-single-frontend-invocation", "-cross-module-optimization",
    "-enable-library-evolution",
}
SKIP_BODIES = "-experimental-skip-non-inlinable-function-bodies"

ASPECT = '''\
def _probe(target, ctx):
    direct = []
    package = ctx.label.package
    if package == "submodules/TelegramPresentationData" and ctx.label.name == "TelegramPresentationData":
        direct = [file for file in target[DefaultInfo].files.to_list()
                  if file.extension in ("swiftmodule", "swiftdoc", "a")]
    if package == "submodules/TelegramUI/Components/Chat/ChatInputAccessoryPanel" and ctx.label.name == "ChatInputAccessoryPanel":
        direct = [file for file in target[DefaultInfo].files.to_list()
                  if file.extension == "swiftmodule"]
    children = []
    for attr in ("deps", "private_deps"):
        deps = getattr(ctx.rule.attr, attr, [])
        if type(deps) == "list":
            children.extend([dep[OutputGroupInfo].jg_swift_probe for dep in deps
                             if type(dep) == "Target" and OutputGroupInfo in dep and
                             hasattr(dep[OutputGroupInfo], "jg_swift_probe")])
    return [OutputGroupInfo(jg_swift_probe = depset(direct = direct, transitive = children))]

probe = aspect(implementation = _probe, attr_aspects = ["deps", "private_deps"])
'''


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_strings(revision):
    def show(path):
        return subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=ROOT)

    manifest = json.loads(show("patches/settings2-13.5/manifest.json"))
    patch = show("patches/settings2-13.5/candidate.patch")
    if sha256(patch) != manifest["patch_sha256"]:
        raise RuntimeError(f"Unverified patch at {revision}")
    marker = f"diff --git a/{STRINGS} b/{STRINGS}\n".encode()
    _, owner = patch.split(marker, 1)
    owner = owner.split(b"\n@@ ", 1)[1]
    owner, separator, _ = owner.partition(b"\ndiff --git ")
    if separator:
        owner += b"\n"
    contents = b"".join(line[1:] for line in owner.splitlines(keepends=True) if line.startswith(b"+"))
    if sha256(contents) != manifest["owners"][STRINGS]["after_sha256"]:
        raise RuntimeError(f"Unverified Swift input at {revision}")
    return contents


def bazel(source, command, *args, **kwargs):
    subprocess.run(["bazelisk", "--nosystem_rc", "--nohome_rc", command, *release_flags(),
                    *args], cwd=source, check=True, **kwargs)


def compiler_plan(source, destination):
    target = f"//{PRODUCER}:TelegramPresentationData"
    expression = f'mnemonic("SwiftCompile|SwiftDeriveFiles", filter("{target}$", deps({APP})))'
    with destination.open("w") as stream:
        bazel(source, "aquery", "--output=jsonproto", "--include_param_files",
              "--noinclude_artifacts", expression, stdout=stream)
    graph = json.loads(destination.read_text())
    return {action["mnemonic"]: action.get("arguments", []) + [
        arg for params in action.get("paramFiles", []) for arg in params.get("arguments", [])
    ] for action in graph["actions"]}


def output_hashes(source):
    out = source / "bazel-out" / CONFIG / "bin"
    paths = (f"{PRODUCER}/TelegramPresentationData.swiftmodule",
             f"{PRODUCER}/TelegramPresentationData.swiftdoc",
             f"{PRODUCER}/libTelegramPresentationData.a",
             f"{CONSUMER}/ChatInputAccessoryPanel.swiftmodule")
    return {path: sha256((out / path).read_bytes()) for path in paths}


def run():
    source = ROOT / "work/swiftgram-src"
    evidence = ROOT / "artifacts/swift-module-probe"
    evidence.mkdir(parents=True, exist_ok=True)
    disk = Path(os.environ["SETTINGS2_RELEASE_CACHE"])
    if not (disk / "ac").is_dir():
        raise RuntimeError("The measured release disk cache was not restored")
    strings = source / STRINGS
    before, after = read_strings(BASELINE), read_strings(EDIT)
    if strings.read_bytes() != after or before == after:
        raise RuntimeError("Expected the two verified source revisions")

    build = source / PRODUCER / "BUILD"
    original = build.read_text()
    anchor = '    name = "TelegramPresentationData",\n'
    if original.count(anchor) != 1 or "split_derived_files_generation" in original:
        raise RuntimeError("Unexpected TelegramPresentationData Swift library rule")
    aspect = source / "build-input/jg_swift_probe"
    aspect.mkdir()
    (aspect / "BUILD.bazel").touch()
    (aspect / "probe.bzl").write_text(ASPECT)

    stock = compiler_plan(source, evidence / "stock.aquery.json")
    checks = {}
    hashes = {}
    try:
        build.write_text(original.replace(anchor, anchor + '''\
    features = [
        "swift.split_derived_files_generation",
        "swift.skip_function_bodies_for_derived_files",
    ],
'''))
        split = compiler_plan(source, evidence / "split.aquery.json")
        for name, plan in (("stock", stock), ("split", split)):
            checks[name] = sorted(OPTIMIZATION_FLAGS.intersection(plan["SwiftCompile"]))
        if (checks["stock"] != checks["split"] or not {"-O", "-Osize"}.intersection(checks["split"])
                or SKIP_BODIES not in split["SwiftDeriveFiles"]
                or SKIP_BODIES in split["SwiftCompile"]):
            raise RuntimeError(f"Probe did not preserve the object compiler mode: {checks}")

        for variant, data in (("baseline", before), ("edit", after)):
            print(f"Building only probe outputs for {variant}, source SHA-256 {sha256(data)}", flush=True)
            strings.write_bytes(data)
            bazel(source, "build", f"--disk_cache={disk}", "--remote_cache=",
                  "--remote_executor=", "--experimental_remote_downloader=", "--bes_backend=",
                  "--remote_verify_downloads", "--noremote_upload_local_results", "--nokeep_going",
                  "--aspects=//build-input/jg_swift_probe:probe.bzl%probe",
                  "--output_groups=jg_swift_probe", "--worker_verbose",
                  "--experimental_profile_additional_tasks=worker_execution",
                  "--experimental_profile_additional_tasks=worker_setup",
                  f"--profile={evidence / (variant + '.profile.gz')}",
                  f"--execution_log_compact_file={evidence / (variant + '.spawn.zst')}",
                  f"--build_event_json_file={evidence / (variant + '.bep.json')}", APP)
            hashes[variant] = output_hashes(source)
            (evidence / f"{variant}.outputs.json").write_text(json.dumps(hashes[variant], indent=2) + "\n")
    finally:
        strings.write_bytes(after)
        build.write_text(original)

    unchanged = {path: digest == hashes["edit"][path] for path, digest in hashes["baseline"].items()}
    result = {"object_optimization_flags": checks, "unchanged_outputs": unchanged}
    print(json.dumps(result, indent=2), flush=True)
    (evidence / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    run()
