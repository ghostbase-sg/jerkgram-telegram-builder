"""Seal or restore a trusted public Bazel disk cache without a GitHub cache save."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile

from cache_snapshot import MAX_UNPACKED_BYTES


SNAPSHOT = "jerkgram-public-bazel-disk-cache-v1"
MAX_ARCHIVE_BYTES = 12 << 30
EXPECTED_FILES = {"cache.json", "cache.tar.zst"}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def check_producer(producer):
    for field in ("source_run", "source_attempt"):
        if not re.fullmatch(r"[1-9][0-9]*", producer[field]):
            raise ValueError(f"Invalid {field}")
    if not re.fullmatch(r"[a-f0-9]{40}", producer["source_sha"]):
        raise ValueError("Invalid source SHA")
    if not re.fullmatch(r"settings2-public-release-v1-[a-f0-9]{64}", producer["toolchain_namespace"]):
        raise ValueError("Invalid toolchain namespace")


def seal(cache, output, producer_path):
    producer = read_json(producer_path)
    check_producer(producer)
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a fresh snapshot destination")
    total_bytes = 0
    for kind in ("ac", "cas"):
        directory = cache / kind
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"Missing cache directory: {kind}")
        files = 0
        for path in directory.rglob("*"):
            attributes = path.lstat()
            mode = attributes.st_mode
            if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise ValueError(f"Unexpected cache file type: {kind}")
            if stat.S_ISREG(mode):
                files += 1
                total_bytes += attributes.st_size
                if total_bytes > MAX_UNPACKED_BYTES:
                    raise ValueError(f"Cache exceeds the {MAX_UNPACKED_BYTES}-byte uncompressed size budget")
        if not files:
            raise ValueError(f"Empty cache directory: {kind}")
    print(f"Verified AC/CAS uncompressed bytes: {total_bytes} / {MAX_UNPACKED_BYTES}", flush=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        snapshot = Path(temp) / "snapshot"
        snapshot.mkdir()
        archive = snapshot / "cache.tar.zst"
        with subprocess.Popen(["tar", "-C", str(cache), "-cf", "-", "ac", "cas"], stdout=subprocess.PIPE) as tar:
            compress = subprocess.run(["zstd", "-q", "-1", "-o", str(archive)], stdin=tar.stdout)
            tar.stdout.close()
            if tar.wait() or compress.returncode:
                raise ValueError("Unable to archive the cache")
        compressed_bytes = archive.stat().st_size
        if compressed_bytes > MAX_ARCHIVE_BYTES:
            raise ValueError(f"Compressed cache exceeds the {MAX_ARCHIVE_BYTES}-byte size budget")
        print(f"Verified AC/CAS compressed bytes: {compressed_bytes} / {MAX_ARCHIVE_BYTES}", flush=True)
        manifest = {**producer, "type": SNAPSHOT, "archive_sha256": sha256(archive)}
        (snapshot / "cache.json").write_text(json.dumps(manifest, indent=2) + "\n")
        snapshot.rename(output)


def restore(bundle, destination, policy, installer):
    expected = {key: policy[key] for key in ("source_sha", "source_run", "source_attempt", "toolchain_namespace")}
    check_producer(expected)
    if "checkout_sha" in policy:
        if not re.fullmatch(r"[a-f0-9]{40}", policy["checkout_sha"]):
            raise ValueError("Invalid pinned checkout SHA")
        expected["checkout_sha"] = policy["checkout_sha"]
    if sha256(installer) != policy["installer_sha256"]:
        raise ValueError("Cache installer is not the pinned version")
    manifest = read_json(bundle / "cache.json")
    if any(manifest.get(key) != value for key, value in expected.items()):
        raise ValueError("Cache was produced by a different invocation or toolchain")
    subprocess.run([
        "python3", "-B", str(installer), str(bundle / "cache.tar.zst"), str(bundle / "cache.json"),
        str(destination), "--source-sha", expected["source_sha"], "--toolchain-namespace",
        expected["toolchain_namespace"],
    ], check=True)


def gh_json(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", endpoint]))


def verified_artifact(policy, repo, artifact, run, jobs):
    expected_run = int(policy["source_run"])
    expected_attempt = int(policy["source_attempt"])
    expected_id = policy["artifact_id"]
    expected_digest = "sha256:" + policy["artifact_zip_sha256"]
    if (artifact["id"] != expected_id or artifact["expired"] or artifact["digest"] != expected_digest
            or artifact["name"] != policy["artifact_name"]
            or artifact["workflow_run"]["id"] != expected_run):
        raise ValueError("Unexpected or expired GitHub artifact")
    if (run["id"] != expected_run or run["run_attempt"] != expected_attempt
            or run["head_sha"] != policy["source_sha"] or run["repository"]["full_name"] != repo
            or run["head_repository"]["full_name"] != repo or run["head_branch"] != policy["source_branch"]
            or run["path"].split("@", 1)[0] != policy["source_workflow"] or run["conclusion"] != "success"
            or run["event"] not in ("push", "workflow_dispatch")):
        raise ValueError("GitHub run does not match the trusted producer")
    if not any(j["name"] == policy["producer_job"] and j["conclusion"] == "success" for j in jobs["jobs"]):
        raise ValueError("Producer job did not succeed")


def unpack_verified(zip_path, bundle, expected_hash):
    if sha256(zip_path) != expected_hash:
        raise ValueError("GitHub artifact ZIP digest differs from the pinned digest")
    with zipfile.ZipFile(zip_path) as archive:
        files = archive.infolist()
        if len(files) != len(EXPECTED_FILES) or {item.filename for item in files} != EXPECTED_FILES:
            raise ValueError("Unexpected cache artifact layout")
        for item in files:
            limit = 16_384 if item.filename == "cache.json" else MAX_ARCHIVE_BYTES
            mode = item.external_attr >> 16
            if item.file_size > limit or stat.S_ISLNK(mode):
                raise ValueError("Unsafe member in the cache artifact")
            with archive.open(item) as source, (bundle / item.filename).open("xb") as target:
                shutil.copyfileobj(source, target)


def restore_github(destination, policy, installer):
    repo = policy["repository"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("Invalid GitHub repository")
    check_producer(policy)
    if (not isinstance(policy["artifact_id"], int) or policy["artifact_id"] <= 0
            or not re.fullmatch(r"[a-f0-9]{64}", policy["artifact_zip_sha256"])):
        raise ValueError("Invalid pinned artifact ID or digest")
    path = f"repos/{repo}/actions/artifacts/{policy['artifact_id']}"
    attempt = f"repos/{repo}/actions/runs/{policy['source_run']}/attempts/{policy['source_attempt']}"
    verified_artifact(policy, repo, gh_json(path), gh_json(attempt), gh_json(attempt + "/jobs?per_page=100"))
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        bundle = Path(temp) / "snapshot"
        bundle.mkdir()
        zip_path = Path(temp) / "artifact.zip"
        with zip_path.open("xb") as stream:
            subprocess.run(["gh", "api", path + "/zip"], stdout=stream, check=True)
        unpack_verified(zip_path, bundle, policy["artifact_zip_sha256"])
        zip_path.unlink()
        restore(bundle, destination, policy, installer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    producer = commands.add_parser("seal")
    producer.add_argument("cache", type=Path)
    producer.add_argument("output", type=Path)
    producer.add_argument("producer", type=Path)
    for name in ("restore", "restore-github"):
        command = commands.add_parser(name)
        if name == "restore":
            command.add_argument("bundle", type=Path)
        command.add_argument("destination", type=Path)
        command.add_argument("policy", type=Path)
        command.add_argument("--installer", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "seal":
        seal(args.cache, args.output, args.producer)
    elif args.command == "restore":
        restore(args.bundle, args.destination, read_json(args.policy), args.installer)
    else:
        restore_github(args.destination, read_json(args.policy), args.installer)


if __name__ == "__main__":
    main()
