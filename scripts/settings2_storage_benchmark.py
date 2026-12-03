"""Measure and relink the real extracted Foundation storage implementation on macOS."""
import json
from pathlib import Path
import statistics
import subprocess
import tempfile

FLAGS = ["-O", "-whole-module-optimization", "-swift-version", "5",
         "-Xfrontend", "-no-serialize-debugging-options", "-avoid-emit-module-source-info"]
HARNESS = """\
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
precondition(check.recoveredMediaBytes == Int64(count * 31 + 17))
precondition(check.messageHistoryBytes == 7 && check.otherBytes == 5)
precondition(check.profileHistoryBytes == 33)
precondition(check.profileDatabaseBytes == 13 && check.profileJournalBytes == 11)
precondition(check.profileAuxiliaryBytes == 9 && !check.incomplete)
let start = DispatchTime.now().uptimeNanoseconds
for _ in 0..<loops {
    let measured = sample()
    checksum += measured.recoveredMediaBytes
}
let elapsed = DispatchTime.now().uptimeNanoseconds - start
precondition(checksum == check.recoveredMediaBytes * Int64(loops))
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


def benchmark(evidence, plain, baseline, edit):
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
        swift("export-main.o", "edited-provider.o", "-o", "relinked")

        rows = []
        for count, loops in ((0, 100), (256, 20), (2048, 2)):
            fixture = work / f"fixture-{count}"
            fixtures(fixture, count)

            def measure(variant):
                return float(subprocess.check_output([str(work / variant), str(fixture), str(count),
                                                      str(loops)], text=True))

            measure("relinked")
            measure("plain")
            measure("export")
            samples = {"plain": [], "export": []}
            for repeat in range(8):
                order = ("plain", "export") if repeat % 2 == 0 else ("export", "plain")
                for variant in order:
                    samples[variant].append(measure(variant))
            rows.append({"synthetic_media_files": count, "samples_ns_per_call": samples,
                         "median_ns_per_call": {v: statistics.median(values) for v, values in samples.items()},
                         "relinked_fixture_pass": True})
        (evidence / "benchmark.json").write_text(json.dumps(rows, indent=2) + "\n")
