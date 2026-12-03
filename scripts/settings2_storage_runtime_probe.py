"""Rebuild the storage microbenchmark and cross-link its caller and provider."""
import argparse
from contextlib import contextmanager
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import random
import shutil
import statistics
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = ROOT / "build190-experiments-fix"
MODULE = "JerkgramStorageMeasurement"
SOURCE_HASHES = (
    "5a41208e8297011c60786971f194e1165aff0508bf87a9974fbbe3b907b9c8ed",
    "ad1196fff1d4b27abae19ca546d7d826e642a965c7e5294243745c5ffe6eeb83",
    "20dfabad36ea0ee91928dc0f1cfc476d2e3255365df042b2729ed8604ad21720",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources(repo):
    sys.path.insert(0, str(repo / "scripts"))
    experiment = importlib.import_module("settings2_swift_experiment")
    benchmark = importlib.import_module("settings2_storage_benchmark")
    owner = str(experiment.OWNER)
    base = repo / "patches/settings2-13.5"
    patch = (base / "candidate.patch").read_bytes()
    manifest = json.loads((base / "manifest.json").read_bytes())
    if digest(patch) != manifest["patch_sha256"]:
        raise ValueError("Candidate patch checksum differs from its manifest")
    section = patch.split(f"diff --git a/{owner} b/{owner}\n".encode(), 1)[1]
    section = section.split(b"diff --git ", 1)[0].split(b"\n@@ ", 1)[1]
    original = b"".join(line[1:] for line in section.splitlines(keepends=True)
                        if line.startswith(b"+"))
    if digest(original) != manifest["owners"][owner]["after_sha256"]:
        raise ValueError("Extracted Swift owner checksum differs from its manifest")
    variants = experiment.storage_sources(original.decode())[:3]
    if tuple(digest(source.encode()) for source in variants) != SOURCE_HASHES:
        raise ValueError("Source checksums differ from the stored Apple benchmark")
    return benchmark, variants


def instrument(harness):
    start = """var cpuStart = timespec()
var cpuEnd = timespec()
precondition(clock_gettime(CLOCK_THREAD_CPUTIME_ID, &cpuStart) == 0)
let start = DispatchTime.now().uptimeNanoseconds"""
    end = """let elapsed = DispatchTime.now().uptimeNanoseconds - start
precondition(clock_gettime(CLOCK_THREAD_CPUTIME_ID, &cpuEnd) == 0)
let cpuElapsed = (Int64(cpuEnd.tv_sec) - Int64(cpuStart.tv_sec)) * 1_000_000_000
    + Int64(cpuEnd.tv_nsec) - Int64(cpuStart.tv_nsec)"""
    return (harness.replace("let start = DispatchTime.now().uptimeNanoseconds", start)
            .replace("let elapsed = DispatchTime.now().uptimeNanoseconds - start", end)
            .replace("print(Double(elapsed) / Double(loops))",
                     r'print("\(elapsed) \(cpuElapsed)")'))


def local_command(work, docker_image):
    @contextmanager
    def session():
        if not docker_image:
            yield lambda *args, **kwargs: subprocess.run(
                args, cwd=work, text=True, capture_output=True, **kwargs
            )
            return
        launch = ["docker", "run", "--detach", "--rm", "--pull=never", "--network", "none",
                  "--user", f"{os.getuid()}:{os.getgid()}",
                  "--volume", f"{work}:{work}", "--workdir", str(work),
                  docker_image, "sleep", "infinity"]
        container = subprocess.check_output(launch, text=True).strip()
        try:
            yield lambda *args, **kwargs: subprocess.run(
                ["docker", "exec", container, *args], text=True, capture_output=True, **kwargs
            )
        finally:
            subprocess.run(["docker", "stop", "--time", "1", container],
                           capture_output=True, check=True)
    return session()


def build(work, run, swift, benchmark, variants, mode, darwin):
    def command(name, *args, optional=False):
        result = run(*args, check=False)
        (work / f"{name}.log").write_text(result.stdout + result.stderr)
        if result.returncode and not optional:
            raise RuntimeError(f"{name} failed. See {work / (name + '.log')}")
        return result.returncode == 0

    def disassemble(file):
        name = f"{file}-disassembly"
        if darwin:
            command(name, "otool", "-tvV", file)
        else:
            command(name, "llvm-objdump", "-dr", file)
        lines = (work / f"{name}.log").read_text().splitlines()
        instructions = "\n".join(line for line in lines if not line.startswith(f"{file}:"))
        return digest(instructions.encode())

    plain, exported, _ = variants
    second = exported if mode == "export" else plain
    second_flags = ["-disable-cmo"] if mode == "no-cmo" else []
    code = {}
    disassembly = {}
    (work / "Main.swift").write_text(benchmark.HARNESS)
    for label, source, flags in (("plain", plain, []), ("test", second, second_flags)):
        (work / "Measurement.swift").write_text(source)
        (work / f"{label}-provider.swift").write_text(source)
        provider = [*swift, *benchmark.FLAGS, *flags, "-warnings-as-errors",
                    "-parse-as-library", "-module-name", MODULE]
        driver = ["-emit-module", "-emit-object", "-emit-module-path", f"{MODULE}.swiftmodule",
                  "-o", f"{label}-provider.o", "Measurement.swift"]
        command(f"{label}-provider-jobs", *provider, *driver, "-driver-print-jobs")
        command(f"{label}-provider-build", *provider, *driver)
        shutil.copyfile(work / f"{MODULE}.swiftmodule", work / f"{label}.swiftmodule")
        command(f"{label}-provider-sil", *provider, "-emit-sil", "Measurement.swift",
                "-o", f"{label}-provider.sil")
        caller = [*swift, *benchmark.FLAGS, "-I", "."]
        command(f"{label}-main-jobs", *caller, "-emit-object", "Main.swift",
                "-o", f"{label}-main.o", "-driver-print-jobs")
        command(f"{label}-main-build", *caller, "-emit-object", "Main.swift",
                "-o", f"{label}-main.o")
        command(f"{label}-main-sil", *caller, "-emit-sil", "Main.swift",
                "-o", f"{label}-main.sil", "-module-name", "main")
        (work / "Main.swift").write_text(instrument(benchmark.HARNESS))
        command(f"{label}-timed-build", *caller, "-emit-object", "Main.swift",
                "-o", f"{label}-timed.o")
        (work / "Main.swift").write_text(benchmark.HARNESS)
        for component in ("provider", "main", "timed"):
            obj = f"{label}-{component}.o"
            if darwin:
                command(f"{label}-{component}-relocations", "otool", "-rv", obj)
            disassembly[obj] = disassemble(obj)
            code[obj] = digest((work / obj).read_bytes())

    links = {}
    for caller in ("plain", "test"):
        for provider in ("plain", "test"):
            variant = f"{caller}-{provider}"
            links[variant] = command(
                f"{variant}-link", *swift, f"{caller}-timed.o", f"{provider}-provider.o",
                "-o", variant, optional=caller != provider,
            )
            if links[variant]:
                code[variant] = digest((work / variant).read_bytes())
                disassembly[variant] = disassemble(variant)
    return code, disassembly, links


def sample(work, run, fixtures, links, counts, loops, groups, seed):
    rng = random.Random(seed)
    variants = [label for label, linked in links.items() if linked]
    variants.append("plain-repeat")
    rows = []
    for count in counts:
        fixture = f"fixture-{count}"
        fixtures(work / fixture, count)
        for group in range(groups):
            rng.shuffle(variants)
            # Each executable gets each launch position once per randomized group.
            shifts = rng.sample(range(len(variants)), len(variants))
            for block, shift in enumerate(shifts):
                order = variants[shift:] + variants[:shift]
                for position, variant in enumerate(order):
                    binary = "plain-plain" if variant == "plain-repeat" else variant
                    result = run(f"./{binary}", fixture, str(count), str(loops), check=False)
                    if result.returncode:
                        raise RuntimeError(f"{binary} failed its fixture checks\n{result.stderr}")
                    wall_ns, thread_cpu_ns = map(int, result.stdout.split())
                    rows.append({"files": count, "group": group, "block": block,
                                 "position": position, "variant": variant,
                                 "wall_ns_per_call": wall_ns / loops,
                                 "thread_cpu_ns_per_call": thread_cpu_ns / loops})
    return rows


def summarize(rows, counts):
    contrasts = {
        "combined": ("test-test", "plain-plain"),
        "caller_with_plain_provider": ("test-plain", "plain-plain"),
        "caller_with_test_provider": ("test-test", "plain-test"),
        "provider_with_plain_caller": ("plain-test", "plain-plain"),
        "provider_with_test_caller": ("test-test", "test-plain"),
        "identical_binary": ("plain-repeat", "plain-plain"),
    }
    summary = {}
    for count in counts:
        blocks = {}
        for row in rows:
            if row["files"] == count:
                key = (row["group"], row["block"])
                blocks.setdefault(key, {})[row["variant"]] = row
        summary[count] = {}
        for name, (test, plain) in contrasts.items():
            deltas = {}
            for clock in ("wall_ns_per_call", "thread_cpu_ns_per_call"):
                samples = [
                    block[test][clock] - block[plain][clock] for block in blocks.values()
                    if test in block and plain in block
                ]
                if samples:
                    deltas[clock] = {
                        "median_delta": statistics.median(samples),
                        "range_delta": [min(samples), max(samples)],
                        "slower_blocks": sum(delta > 0 for delta in samples),
                        "blocks": len(samples),
                    }
            if deltas:
                summary[count][name] = deltas
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=REPOSITORY)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("export", "no-cmo", "aa"), default="export")
    parser.add_argument("--docker-image", help="Use an already-installed Linux Swift image")
    parser.add_argument("--counts", type=int, nargs="+", default=[2048, 256, 0])
    parser.add_argument("--loops", type=int, default=12)
    parser.add_argument("--groups", type=int, default=4)
    parser.add_argument("--seed", type=int, default=47137430717)
    args = parser.parse_args()
    if args.loops < 1 or args.groups < 1 or min(args.counts) < 0:
        parser.error("Use positive loops and groups and nonnegative file counts")
    if len(args.counts) != len(set(args.counts)):
        parser.error("File counts must be distinct")
    benchmark, variants = sources(args.repo.resolve())
    work = args.output.resolve()
    work.mkdir(parents=True)
    darwin = platform.system() == "Darwin" and not args.docker_image
    swift = ["xcrun", "swiftc"] if darwin else ["swiftc"]
    with local_command(work, args.docker_image) as run:
        version = run(*swift, "--version", check=True).stdout.strip()
        os_version = run("uname", "-a", check=True).stdout.strip()
        code, disassembly, links = build(work, run, swift, benchmark, variants, args.mode, darwin)
        rows = sample(work, run, benchmark.fixtures, links, args.counts, args.loops,
                      args.groups, args.seed)
    data = {"swift": version, "os": os_version, "mode": args.mode, "seed": args.seed,
            "loops": args.loops, "groups": args.groups, "source_sha256": SOURCE_HASHES,
            "binary_sha256": code, "disassembly_sha256": disassembly, "links": links,
            "summary": summarize(rows, args.counts), "samples": rows}
    (work / "results.json").write_text(json.dumps(data, indent=2) + "\n")
    print(work / "results.json")


if __name__ == "__main__":
    main()
