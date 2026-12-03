"""Measure and relink the real extracted Foundation storage implementation on macOS."""
import json
from pathlib import Path
import statistics
import subprocess
import tempfile

FLAGS = ["-O", "-whole-module-optimization", "-swift-version", "5",
         "-Xfrontend", "-no-serialize-debugging-options", "-avoid-emit-module-source-info"]
HARNESS = r"""
import Foundation
import Dispatch
import JerkgramStorageMeasurement

let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let count = Int(CommandLine.arguments[2])!
let loops = Int(CommandLine.arguments[3])!
let account = root.appendingPathComponent("account")
let media = root.appendingPathComponent("media")
let profile = root.appendingPathComponent("profile")
var checksum: Int64 = 0

func sample() -> JerkgramLocalStorageMeasurement {
    JerkgramLocalStorageMeasurement.measure(accountDirectory: account, mediaDirectory: media, profileDirectory: profile)
}

let check = sample()
func expect<T: Equatable>(_ name: String, _ actual: T, _ expected: T) {
    if actual != expected {
        fputs("FAIL \(name) actual=\(actual) expected=\(expected) account=\(account.path)\n", stderr)
        if let entries = FileManager.default.enumerator(at: account, includingPropertiesForKeys: nil) {
            for case let file as URL in entries {
                fputs("entry=\(file.path) relative=\(String(file.path.dropFirst(account.path.count + 1)))\n", stderr)
            }
        }
        preconditionFailure("Storage fixture mismatch")
    }
}
expect("recoveredMediaBytes", check.recoveredMediaBytes, Int64(count * 31 + 17))
expect("messageHistoryBytes", check.messageHistoryBytes, 7)
expect("otherBytes", check.otherBytes, 5)
expect("profileHistoryBytes", check.profileHistoryBytes, 33)
expect("profileDatabaseBytes", check.profileDatabaseBytes, 13)
expect("profileJournalBytes", check.profileJournalBytes, 11)
expect("profileAuxiliaryBytes", check.profileAuxiliaryBytes, 9)
expect("incomplete", check.incomplete, false)
let start = DispatchTime.now().uptimeNanoseconds
for _ in 0..<loops {
    let measured = sample()
    checksum += measured.recoveredMediaBytes
}
let elapsed = DispatchTime.now().uptimeNanoseconds - start
expect("timed checksum", checksum, check.recoveredMediaBytes * Int64(loops))
let missing = root.appendingPathComponent("missing", isDirectory: true)
let rejected = JerkgramLocalStorageMeasurement.measure(
    accountDirectory: root.appendingPathComponent("account-link", isDirectory: true),
    mediaDirectory: missing, profileDirectory: missing
)
expect("symlink account root incomplete", rejected.incomplete, true)
expect("symlink account root media bytes", rejected.recoveredMediaBytes, 0)
expect("symlink account root message bytes", rejected.messageHistoryBytes, 0)
expect("symlink account root other bytes", rejected.otherBytes, 0)
print(Double(elapsed) / Double(loops))
"""


def fixtures(root, count):
    for name in ("account/media", "media", "profile"):
        (root / name).mkdir(parents=True)
    file_sizes = {"account/media/recovered": 17, "account/events.jsonl": 7, "account/config": 5,
                  "profile/history-v2.sqlite": 13, "profile/history-v2.sqlite-wal": 11,
                  "profile/legacy": 9, "media/.hidden": 160}
    for path, size in file_sizes.items():
        (root / path).write_bytes(b"x" * size)
    for i in range(count):
        (root / f"media/{i}").write_bytes(b"y" * 31)
    (root / "media/skip-symlink").symlink_to(root / "media/.hidden")
    (root / "account-link").symlink_to(root / "account", target_is_directory=True)


def benchmark(evidence, plain, baseline, edit, *, validate_only=False):
    evidence.mkdir()
    with tempfile.TemporaryDirectory(prefix="settings2-storage-benchmark-") as directory:
        work = Path(directory)

        def swift(*args):
            subprocess.run(["xcrun", "swiftc", *args], cwd=work, check=True)

        def producer(content, variant):
            (work / "Measurement.swift").write_text(content)
            swift(*FLAGS, "-warnings-as-errors", "-parse-as-library", "-module-name",
                  "JerkgramStorageMeasurement", "-emit-module", "-emit-object", "-emit-module-path",
                  "JerkgramStorageMeasurement.swiftmodule", "-o", f"{variant}-provider.o",
                  "Measurement.swift")

        (work / "Main.swift").write_text(HARNESS)
        producer(plain, "plain")
        swift(*FLAGS, "-I", ".", "-emit-object", "Main.swift", "-o", "plain-main.o")
        swift("plain-main.o", "plain-provider.o", "-o", "plain")
        producer(baseline, "export")
        swift(*FLAGS, "-I", ".", "-emit-object", "Main.swift", "-o", "export-main.o")
        swift("export-main.o", "export-provider.o", "-o", "export")
        producer(edit, "edited")
        swift(*FLAGS, "-I", ".", "-emit-object", "Main.swift", "-o", "fresh-edited-main.o")
        swift("fresh-edited-main.o", "edited-provider.o", "-o", "fresh-edited")
        swift("export-main.o", "edited-provider.o", "-o", "relinked")

        cases = []
        failures = []
        rows = []
        for count, loops in ((0, 100), (256, 20), (2048, 2)):
            fixture = work / f"fixture-{count}"
            fixtures(fixture, count)
            alias = work / f"alias-{count}"
            alias.symlink_to(fixture, target_is_directory=True)

            def measure(variant):
                return float(subprocess.check_output([str(work / variant), str(fixture), str(count),
                                                      str(loops)], text=True))

            for root in (fixture, alias):
                for variant in ("plain", "export", "fresh-edited", "relinked"):
                    check = subprocess.run([str(work / variant), str(root), str(count), str(loops)],
                                           text=True, capture_output=True)
                    cases.append({"variant": variant, "files": count, "root": root.name,
                                  "returncode": check.returncode, "stderr": check.stderr, "stdout": check.stdout})
                    (evidence / "relink-checks.json").write_text(json.dumps(cases, indent=2) + "\n")
                    if check.returncode:
                        failures.append(f"{variant}/{root.name}")
                        print(f"{failures[-1]} returned {check.returncode}\n{check.stderr}", flush=True)
            if failures or validate_only:
                continue
            samples = {"plain": [], "export": []}
            for repeat in range(8):
                order = ("plain", "export") if repeat % 2 == 0 else ("export", "plain")
                for variant in order:
                    samples[variant].append(measure(variant))
            rows.append({"synthetic_media_files": count, "samples_ns_per_call": samples,
                         "median_ns_per_call": {v: statistics.median(values) for v, values in samples.items()},
                         "relinked_fixture_pass": True})
        if failures:
            raise RuntimeError(f"Failed storage fixture variants: {', '.join(failures)}")
        if not validate_only:
            (evidence / "benchmark.json").write_text(json.dumps(rows, indent=2) + "\n")
