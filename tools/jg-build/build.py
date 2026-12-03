#!/usr/bin/env python3
"""Shared Bazel cache policy, release telemetry and IPA packaging recovery."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit
import zipfile

from evidence import ELAPSED, PROCESSES, FIRST_ERROR, bazel_metrics

RAW_NAME = "Telegram-RAW-UNVERIFIED.ipa"
MANIFEST_NAME = "compiled.json"
SIGNING_SUFFIXES = {".mobileprovision", ".p12", ".pfx", ".pem", ".key", ".keychain", ".keychain-db"}
CREDENTIAL_ENV = {
    "JERKGRAM_TELEGRAM_API_HASH", "CERT_B64", "PROF_B64", "P12_PASSWORD", "KEYCHAIN_PASSWORD",
    "MATCH_PASSWORD", "APPLE_CERTIFICATE", "APPLE_CERTIFICATE_PASSWORD", "APPLE_PROVISIONING_PROFILE",
}
RELEASE_PUBLIC_FLAGS = {
    "--//Telegram:disableProvisioningProfiles=true", "--features=disable_legacy_signing",
}
IDENTITY_KEYS = {
    "repository": r"[\w.-]+/[\w.-]+", "source_sha": r"[a-f0-9]{40}", "run_id": r"[1-9][0-9]*",
    "run_attempt": r"[1-9][0-9]*", "variant": r"[a-z0-9][a-z0-9-]*",
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check_public(root, env):
    bad = sorted(key for key in CREDENTIAL_ENV if env.get(key) and
                 not (key == "JERKGRAM_TELEGRAM_API_HASH" and env[key] == "0" * 32))
    if bad:
        raise ValueError("Public compile received credential variables: " + ", ".join(bad))
    config = root / "build-input/configuration-repository"
    variables = config / "variables.bzl"
    if not variables.is_file() or variables.is_symlink() or config.is_symlink():
        raise ValueError("Expected a materialized public configuration")
    values = re.findall(r"^\s*telegram_api_hash\s*=\s*(.*?)\s*$", variables.read_text(), re.M)
    if values != ['"' + "0" * 32 + '"']:
        raise ValueError("Public compile requires the synthetic API hash")
    for path in config.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symlink in public configuration")
        if path.suffix.lower() not in SIGNING_SUFFIXES:
            continue
        # Some Apple BUILD rules declare the upstream examples even with provisioning disabled.
        public_example = root / "build-system/example-configuration" / path.relative_to(config)
        if path.suffix != ".mobileprovision" or not public_example.is_file() or sha256(path) != sha256(public_example):
            raise ValueError("Unexpected signing input in public configuration")


def cache_flags(mode, disk, endpoint):
    if endpoint:
        parsed = urlsplit(endpoint)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Remote cache requires a credential-free HTTPS namespace URL")
    return [
        f"--disk_cache={disk or ''}", f"--remote_cache={endpoint}",
        "--remote_executor=", "--experimental_remote_downloader=", "--bes_backend=",
        "--remote_verify_downloads",
        "--remote_upload_local_results" if mode == "public" else "--noremote_upload_local_results",
    ]


def tls_flags(workspace, env, endpoint):
    names = {
        "JG_CACHE_TLS_CA": "--tls_certificate",
        "JG_CACHE_TLS_CERT": "--tls_client_certificate",
        "JG_CACHE_TLS_KEY": "--tls_client_key",
    }
    if not endpoint:
        return []
    if bool(env.get("JG_CACHE_TLS_CERT")) != bool(env.get("JG_CACHE_TLS_KEY")):
        raise ValueError("Both cache client TLS files are required")
    result = []
    for key, option in names.items():
        if env.get(key):
            path = Path(env[key]).resolve(strict=True)
            if path.is_relative_to(workspace) or not path.is_file():
                raise ValueError("TLS files must be outside the source checkout")
            result.append(f"{option}={path}")
    return result


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    result = path.with_suffix(path.suffix + ".tmp")
    result.write_text(json.dumps(value, indent=2) + "\n")
    result.replace(path)


def compile_release(args):
    workspace = Path.cwd()
    flags = args.flags
    if not flags:
        raise ValueError("Expected Bazel flags and targets after --")
    # Keep cache routing under this wrapper's control, including for flags read from the workspace rc.
    reserved = ("--disk_cache", "--remote_", "--noremote_", "--experimental_remote_downloader",
                "--flagfile", "--profile", "--execution_log_", "--bes_backend", "--tls_", "--credential_helper")
    if any(flag.startswith(reserved) for flag in flags):
        raise ValueError("Pass cache or diagnostics settings through jg-build options")
    if args.mode == "public":
        check_public(workspace, os.environ)
        for flag in RELEASE_PUBLIC_FLAGS:
            name = flag.split("=")[0]
            if [value for value in flags if value.split("=")[0] == name] != [flag]:
                raise ValueError("Missing or repeated public compile flag: " + name)
    elif args.profile or args.execution_log or args.execution_json:
        raise ValueError("Raw Bazel diagnostics require a public compile")
    options = cache_flags(args.mode, args.disk_cache, args.remote_cache)
    options += tls_flags(workspace, os.environ, args.remote_cache)
    if args.profile:
        args.profile.parent.mkdir(parents=True, exist_ok=True)
        options.append(f"--profile={args.profile.resolve()}")
    if args.execution_log:
        args.execution_log.parent.mkdir(parents=True, exist_ok=True)
        options.append(f"--execution_log_compact_file={args.execution_log.resolve()}")
    if args.execution_json:
        args.execution_json.parent.mkdir(parents=True, exist_ok=True)
        options += [f"--execution_log_json_file={args.execution_json.resolve()}", "--noexecution_log_sort"]
    if args.disk_cache and args.cache_size:
        options += [f"--experimental_disk_cache_gc_max_size={args.cache_size}",
                    f"--experimental_disk_cache_gc_idle_delay={args.cache_idle_delay}"]
    startup = [args.bazel, "--nosystem_rc", "--nohome_rc"]
    if args.output_base:
        startup.append(f"--output_base={args.output_base.resolve()}")
    command = [*startup, "build", *options, *flags]
    lines = []
    first_error = None
    wall_start = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace", bufsize=1) as proc:
        for line in proc.stdout:
            print(line, end="", flush=True)
            if ELAPSED.search(line) or PROCESSES.search(line):
                lines.append(line)
            if first_error is None and FIRST_ERROR.search(line):
                first_error = round(time.monotonic() - start, 3)
        returncode = proc.wait()
    builds = bazel_metrics(lines)
    report = {
        "schema": 1, "mode": args.mode, "cache_disk_enabled": bool(args.disk_cache),
        "cache_remote_enabled": bool(args.remote_cache), "started_utc": wall_start,
        "wall_seconds": round(time.monotonic() - start, 3), "first_error_seconds": first_error,
        "exit_code": returncode, "bazel": builds[-1] if builds else None,
    }
    write_json(args.metrics, report)
    print("JERKGRAM_BUILD_METRICS " + json.dumps(report, separators=(",", ":")), flush=True)
    return returncode if returncode >= 0 else 128 - returncode


def identity(values):
    for key, pattern in IDENTITY_KEYS.items():
        if not isinstance(values.get(key), str) or not re.fullmatch(pattern, values[key]):
            raise ValueError("Invalid compiled artifact identity: " + key)
    return {key: values[key] for key in IDENTITY_KEYS}


def seal(raw, directory, values):
    metadata = identity(values)
    with zipfile.ZipFile(raw) as archive:
        plists = [name for name in archive.namelist()
                  if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", name)]
        if len(plists) != 1:
            raise ValueError("Bazel archive must contain one main app plist")
    directory.mkdir(mode=0o700)
    destination = directory / RAW_NAME
    shutil.copyfile(raw, destination)
    write_json(directory / MANIFEST_NAME, {
        "schema": 1, "status": "compiled-unverified", **metadata,
        "bytes": destination.stat().st_size, "sha256": sha256(destination),
    })


def repack(directory, values, command):
    expected = identity(values)
    raw = directory / RAW_NAME
    manifest = directory / MANIFEST_NAME
    if manifest.is_symlink() or raw.is_symlink() or not raw.is_file():
        raise ValueError("Invalid compiled artifact files")
    report = json.loads(manifest.read_text())
    if report.get("schema") != 1 or report.get("status") != "compiled-unverified" or identity(report) != expected:
        raise ValueError("Compiled artifact provenance mismatch")
    if raw.stat().st_size != report.get("bytes") or sha256(raw) != report.get("sha256"):
        raise ValueError("Compiled IPA checksum mismatch")
    if not command:
        raise ValueError("Expected the existing packager command after --")
    subprocess.run([*command, str(raw.resolve())], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    compile_parser = commands.add_parser("compile")
    compile_parser.add_argument("--bazel", default="bazelisk")
    compile_parser.add_argument("--mode", choices=("private", "public"), default="private")
    compile_parser.add_argument("--metrics", type=Path, required=True)
    compile_parser.add_argument("--output-base", type=Path)
    compile_parser.add_argument("--disk-cache", type=lambda value: Path(value).resolve())
    compile_parser.add_argument("--remote-cache", default="")
    compile_parser.add_argument("--cache-size")
    compile_parser.add_argument("--cache-idle-delay", default="2s")
    compile_parser.add_argument("--profile", type=Path)
    execution = compile_parser.add_mutually_exclusive_group()
    execution.add_argument("--execution-log", type=Path, help="compact Bazel execution log")
    execution.add_argument("--execution-json", type=Path, help="verbose SpawnExec JSON for a focused experiment")
    for name in ("seal", "repack"):
        command = commands.add_parser(name)
        command.add_argument("directory", type=Path)
        for key in IDENTITY_KEYS:
            command.add_argument("--" + key.replace("_", "-"), required=True)
        if name == "seal":
            command.add_argument("--raw", type=Path, required=True)
    args, tail = parser.parse_known_args()
    if tail and (tail[0] != "--" or args.command == "seal"):
        parser.error("Pass Bazel flags or packager arguments after --")
    try:
        if args.command == "compile":
            args.flags = tail[1:]
            return compile_release(args)
        if args.command == "seal":
            seal(args.raw, args.directory, vars(args))
        else:
            repack(args.directory, vars(args), tail[1:])
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        print(f"jg-build: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
