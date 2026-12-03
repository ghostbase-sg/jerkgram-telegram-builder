"""Settings 2 release adapter for a compile job without app credentials."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from apply_jerkgram_build124_telegram_api_credentials1 import EXPECTED_API_ID
from compile_settings2_135_modules import owner_packages, product_graph_targets
from configure_jg13 import configure_build_inputs
from materialize_settings2_135 import BASE, materialize, verify
from settings2_release import ROOT, configuration

API_KEY = "JerkgramTelegramAPIHash"
APP = "//Telegram:Telegram"
CONFIG_OWNER = "submodules/BuildConfig/Sources/BuildConfig.m"

API_ANCHOR = "_apiHash = @(APP_CONFIG_API_HASH);"
PACKAGED_API_ASSIGNMENT = f'''id packagedHash = [[NSBundle mainBundle] objectForInfoDictionaryKey:@"{API_KEY}"];
        _apiHash = [packagedHash isKindOfClass:[NSString class]] && [packagedHash length] == 32
            ? packagedHash : @(APP_CONFIG_API_HASH);'''


def verify_overlay(owner):
    text = owner.read_text()
    if text.count(PACKAGED_API_ASSIGNMENT) != 1 or API_ANCHOR in text:
        raise RuntimeError("Unexpected packaged API overlay")
    return text.replace(PACKAGED_API_ASSIGNMENT, API_ANCHOR).encode()


def public_inputs(source):
    # This job has no packaging credentials. Construct the exact production
    # identity with only the hash replaced before Bazel's first invocation.
    if any(os.getenv(name) for name in ("JERKGRAM_TELEGRAM_API_ID", "JERKGRAM_TELEGRAM_API_HASH",
                                       "CERT_B64", "PROF_B64", "P12_PASSWORD", "KEYCHAIN_PASSWORD")):
        raise RuntimeError("Compile job received packaging credentials")
    configure_build_inputs(source, configuration(), api=(EXPECTED_API_ID, "0" * 32))
    owner = source / CONFIG_OWNER
    text = owner.read_text()
    if text.count(API_ANCHOR) != 1:
        raise RuntimeError("Unexpected 13.5 BuildConfig owner")
    owner.write_text(text.replace(API_ANCHOR, PACKAGED_API_ASSIGNMENT))
    # Copy only the BUILD declarations for compatibility with the external repo.
    # An unexpected selected profile now fails instead of reaching a compiler action.
    for path in (source / "build-input/configuration-repository").rglob("*.mobileprovision"):
        path.unlink()


def prepare_public_source(source):
    materialize(source, synthetic=True)
    public_inputs(source)


def verify_public_source(source):
    owner = source / CONFIG_OWNER
    packaged = owner.read_bytes()
    canonical = verify_overlay(owner)
    owner.write_bytes(canonical)
    try:
        verify(source, True)
    finally:
        owner.write_bytes(packaged)


def release_flags():
    return ["-c", "opt", "--ios_multi_cpus=arm64", "--check_direct_dependencies=off",
            "--//Telegram:disableExtensions=false", "--//Telegram:disableProvisioningProfiles=true",
            "--//Telegram:embedWatchApp=false", "--features=disable_legacy_signing",
            f"--define=buildNumber={configuration()['build_number']}"]


def configured_labels(output):
    return {match[1].removeprefix("@@") for line in output.splitlines()
            if (match := re.fullmatch(r"(.*) \((?:[a-f0-9]+|null)\)", line))}


def configured_coverage(source, bazel, flags, evidence):
    owners = json.loads((BASE / "manifest.json").read_text())["owners"]
    targets, libraries = product_graph_targets(source, bazel, owners, with_libraries=True)
    _, sources = owner_packages(source, owners)
    command = [bazel, "--nosystem_rc", "--nohome_rc", "cquery", *flags,
               "--output=label", f"deps({APP})"]
    output = subprocess.check_output(command, cwd=source, text=True)
    labels = configured_labels(output)
    # The unconfigured compatibility selector already verifies ownership and
    # consumers. Verify the configured app contains its compile roots and inputs.
    missing = (set(targets) | sources) - labels
    (evidence / "compatibility.json").write_text(json.dumps({
        "root_targets": targets, "source_count": len(sources), "missing": sorted(missing),
        "compatibility_libraries": len(libraries), "unconfigured_only_libraries": sorted(libraries - labels)
    }, indent=2) + "\n")
    if missing:
        raise RuntimeError(f"Configured app is missing compatibility coverage: {sorted(missing)}")
    print(f"Configured release closure covers {len(libraries & labels)}/{len(libraries)} compatibility libraries and {len(sources)} changed code inputs", flush=True)
    if "//Telegram:TelegramWatchApp" in labels:
        raise RuntimeError("Unexpected Watch app in the device release configuration")


def compile_app(source):
    evidence = ROOT / "artifacts/phase1"
    evidence.mkdir(parents=True, exist_ok=True)
    bazel = os.environ.get("BAZEL_BIN", "bazelisk")
    flags = release_flags()
    configured_coverage(source, bazel, flags, evidence)
    args = [sys.executable, "-B", str(ROOT / "tools/jg-build/build.py"), "compile",
            "--mode", "public", "--bazel", bazel, "--metrics", str(evidence / "metrics.json"),
            "--profile", str(evidence / "bazel.profile.gz"),
            "--execution-log", str(evidence / "spawn.zst")]
    if cache := os.environ.get("SETTINGS2_RELEASE_CACHE"):
        args += ["--disk-cache", cache, "--cache-size", "6G"]
    if endpoint := os.environ.get("SETTINGS2_PUBLIC_CACHE_ENDPOINT"):
        args += ["--remote-cache", endpoint]
    return subprocess.call([*args, "--", *flags, "--nokeep_going",
                            "--experimental_profile_additional_tasks=worker_execution",
                            "--experimental_profile_additional_tasks=worker_setup",
                            "--experimental_profile_additional_tasks=worker_borrow",
                            "--experimental_profile_additional_tasks=worker_working",
                            "--experimental_ui_max_stdouterr_bytes=10485760", APP], cwd=source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-public", action="store_true")
    mode.add_argument("--verify-public", action="store_true")
    options = parser.parse_args()
    source = options.source.resolve()
    if options.prepare_public:
        prepare_public_source(source)
    elif options.verify_public:
        verify_public_source(source)
    else:
        sys.exit(compile_app(source))
