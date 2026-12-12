"""B0: fresh, unsigned experiment workspace; never use product source or secrets."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess

OFFICIAL = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
HERE = Path(__file__).resolve().parent
SCRATCH = Path(os.environ["CAMPAIGN_SCRATCH"]).resolve()
EVIDENCE = Path(os.environ["CAMPAIGN_EVIDENCE"]).resolve()
SOURCE = SCRATCH / "official"
FIXTURE = "JerkgramCampaign02"
BAZEL = SCRATCH / "bazel-9.2.0-darwin-arm64"

def run(args, cwd=None):
    print("+", " ".join(map(str, args)), flush=True)
    return subprocess.check_output(list(map(str, args)), cwd=cwd, text=True, stderr=subprocess.STDOUT).strip()

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")

def main():
    EVIDENCE.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=False)
    receipt = {"official_pin": OFFICIAL, "status": "started", "checks": {}}
    def record(key, value):
        receipt["checks"][key] = value
        write_json(EVIDENCE / "b0.json", receipt)
    try:
        assert platform.system() == "Darwin" and platform.machine() == "arm64"
        xcode = run(["xcodebuild", "-version"])
        swift = run(["xcrun", "swiftc", "--version"])
        record("toolchain", {"xcode": xcode, "swift": swift, "macos": run(["sw_vers"]), "sdk": run(["xcrun", "--sdk", "iphoneos", "--show-sdk-version"])})
        assert xcode.splitlines()[0] == "Xcode 27.1"
        assert re.search(r"Swift version 6\.4\b", swift), swift
        assert shutil.which("zstd"), "Owner: provision zstd on approved runner"
        # New dedicated checkout. No runner keychain, credentials or product materializer.
        SOURCE.mkdir()
        run(["git", "init", "-q", SOURCE])
        run(["git", "remote", "add", "origin", "https://github.com/TelegramMessenger/Telegram-iOS.git"], SOURCE)
        run(["git", "fetch", "--depth=1", "origin", OFFICIAL], SOURCE)
        run(["git", "checkout", "--detach", "FETCH_HEAD"], SOURCE)
        actual = run(["git", "rev-parse", "HEAD"], SOURCE)
        assert actual == OFFICIAL
        versions = json.loads((SOURCE / "versions.json").read_text())
        assert versions["xcode"] == "27.1" and versions["bazel"].split(":")[0] == "9.2.0"
        # Match Official's build-system/Make/BazelLocation.py without changing any shared tool installation.
        expected = versions["bazel"].split(":")[1]
        run(["curl", "--fail", "--location", "--retry", "3", "--silent", "--show-error",
             f"https://github.com/bazelbuild/bazel/releases/download/9.2.0/{BAZEL.name}", "--output", BAZEL])
        if sha(BAZEL) != expected:
            raise RuntimeError("Downloaded Bazel SHA-256 differs from Official versions.json")
        BAZEL.chmod(0o700)
        bazel = run([BAZEL, "--version"], SOURCE)
        assert bazel.splitlines()[-1] == "bazel 9.2.0", bazel
        record("official", {"head": actual, "verified_bazel_sha256": expected, "versions": versions, "bazel": bazel,
                            "module_sha256": sha(SOURCE / "MODULE.bazel"),
                            "lock_sha256": sha(SOURCE / "MODULE.bazel.lock")})
        run(["git", "submodule", "update", "--init", "--recursive", "--depth", "1", "--jobs", "4"], SOURCE)
        pins = dict((p, h) for h, p in (line.split() for line in (HERE / "gitlinks.txt").read_text().splitlines()))
        status = run(["git", "submodule", "status", "--recursive"], SOURCE)
        # check exact top-level gitlinks; nested status must also be clean.
        assert status and all(re.fullmatch(r"[0-9a-f]{40}", line.split()[0]) for line in status.splitlines())
        actual_pins = {p: run(["git", "rev-parse", "HEAD"], SOURCE / p) for p in pins}
        record("gitlinks", actual_pins)
        assert actual_pins == pins
        assert not run(["git", "status", "--porcelain"], SOURCE)
        # Satisfy root module's local override only. No provisioning data/API credentials.
        conf = SOURCE / "build-input/configuration-repository"
        conf.mkdir(parents=True)
        (conf / "MODULE.bazel").write_text('module(name = "build_configuration")\n')
        (conf / "BUILD.bazel").write_text("")
        shutil.copytree(HERE / "fixture", SOURCE / FIXTURE)
        record("configuration", {"scope": "unsigned independent libraries; empty local module; no Telegram app target",
                                  "module_sha256": sha(conf / "MODULE.bazel")})
        fixture_hashes = {str(p.relative_to(HERE)): sha(p) for p in sorted(HERE.rglob("*")) if p.is_file()}
        fingerprint = hashlib.sha256(json.dumps([receipt["checks"], fixture_hashes], sort_keys=True).encode()).hexdigest()
        record("experiment_fingerprint", fingerprint)
        record("fixture_hashes", fixture_hashes)
        receipt["status"] = "ready_for_isolated_library_attempt"
        write_json(EVIDENCE / "b0.json", receipt)
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            print(f"fingerprint={fingerprint}", file=f)
    except Exception as exc:
        receipt["status"] = "blocked"
        receipt["error"] = str(exc)
        if isinstance(exc, subprocess.CalledProcessError):
            receipt["command_output_tail"] = (exc.output or "")[-6000:]
        write_json(EVIDENCE / "b0.json", receipt)
        raise

if __name__ == "__main__":
    main()
