"""Verify the source checkout and prepare only Build 183 build inputs."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from package_jg13 import sha256_file
from jerkgram_finalize_build126_keychain_package1 import EXPECTED_SHA256
from jerkgram_finalize_build128_file_picker_package1 import FILE_PICKER_SHA256


KIT = Path(__file__).resolve().parents[1]
SOURCE = KIT.parents[1]


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True)


def verify_dependencies(prepare):
    lock = json.loads((KIT / "dependencies.json").read_text())
    for name, pin in lock["gitlinks"].items():
        if git(SOURCE, "ls-tree", "HEAD", "--", name).split()[:3] != ["160000", "commit", pin]:
            raise RuntimeError(f"Unexpected gitlink: {name}")
        if git(SOURCE / name, "rev-parse", "HEAD").strip() != pin:
            raise RuntimeError(f"Unexpected dependency checkout: {name}")

    wallet = lock["wallet_lfs"]
    if prepare:
        subprocess.run(
            ["git", "-C", str(SOURCE / wallet["root"]), "lfs", "pull",
             "--include=" + ",".join(wallet["files"]), "--exclude="],
            check=True,
        )
    for resource, expected in wallet["files"].items():
        path = SOURCE / wallet["root"] / resource
        if path.stat().st_size != expected["size"] or sha256_file(path) != expected["sha256"]:
            raise RuntimeError(f"Unexpected LFS object: {resource}")

    rules = lock["rules_apple"]
    dependency = SOURCE / rules["root"]
    path = dependency / rules["path"]
    if prepare and sha256_file(path) == rules["before"]:
        patch = KIT / "rules-apple-unsigned.patch"
        subprocess.run(["git", "-C", str(dependency), "apply", "--unidiff-zero", "--check", str(patch)], check=True)
        subprocess.run(["git", "-C", str(dependency), "apply", "--unidiff-zero", str(patch)], check=True)
    if sha256_file(path) != rules["after"]:
        raise RuntimeError("Unexpected rules_apple preparation result")

    allowed = {wallet["root"]: set(wallet["files"]), rules["root"]: {rules["path"]}}
    for name in lock["gitlinks"]:
        dirt = git(SOURCE / name, "status", "--porcelain=v1", "--untracked-files=no").splitlines()
        if any(not row.startswith(" M ") or row[3:] not in allowed.get(name, set()) for row in dirt):
            raise RuntimeError(f"Unexpected dependency modifications: {name}")


def configure():
    api_id = os.environ.get("JERKGRAM_TELEGRAM_API_ID", "").strip()
    api_hash = os.environ.get("JERKGRAM_TELEGRAM_API_HASH", "").strip()
    if api_id != "22732185" or not re.fullmatch(r"[0-9a-fA-F]{32}", api_hash):
        raise RuntimeError("Missing or invalid Build 183 Telegram API configuration")
    target = SOURCE / "build-input/configuration-repository"
    if target.exists():
        raise RuntimeError("Build configuration destination already exists")
    shutil.copytree(SOURCE / "build-system/example-configuration", target)
    (target / "MODULE.bazel").write_text('module(name = "build_configuration", version = "0.0.0")\n')
    variables = target / "variables.bzl"
    content = variables.read_text()
    config = json.loads((KIT / "jerkgram-migration.json").read_text())
    for key, value in (
        ("telegram_bundle_id", config["bundle_id"]),
        ("telegram_app_specific_url_scheme", config["url_scheme"]),
        ("telegram_api_id", api_id),
        ("telegram_api_hash", api_hash.lower()),
    ):
        content, count = re.subn(rf'(?m)^{key}\s*=\s*"[^"]*"[^\S\n]*$', f'{key} = "{value}"', content)
        if count != 1:
            raise RuntimeError(f"Expected exactly one config assignment: {key}")
    variables.write_text(content + '\ntelegram_bazel_path = "."\ntelegram_use_xcode_managed_codesigning = False\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-dependencies", action="store_true")
    parser.add_argument("--configure", action="store_true")
    parser.add_argument("--source-sha")
    args = parser.parse_args()
    if args.source_sha and (
        git(SOURCE, "rev-parse", "HEAD").strip() != args.source_sha
        or git(SOURCE, "status", "--porcelain", "--ignore-submodules=all")
    ):
        raise RuntimeError("Expected clean source at the dispatched SHA")
    verify_dependencies(args.prepare_dependencies)
    for name, expected in (
        ("FilePickerFix.dylib", FILE_PICKER_SHA256),
        ("sideloadKeychainFix.dylib", EXPECTED_SHA256),
    ):
        if sha256_file(KIT / "assets" / name) != expected:
            raise RuntimeError(f"Unexpected packaging asset: {name}")
    if args.configure:
        configure()
    print("Source, dependencies and packaging inputs verified")


if __name__ == "__main__":
    main()
