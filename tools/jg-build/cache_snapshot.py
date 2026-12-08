"""Install a trusted, checksummed public AC/CAS transfer safely."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import os
import shutil
import subprocess
import tarfile
import tempfile

KINDS = {"ac", "cas"}
# One shared budget for both seal and safe extraction. Build 201 crossed
# the old 20 GiB cap (20.46 GiB); 24 GiB keeps bounded validation and headroom.
MAX_UNPACKED_BYTES = 24 << 30


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def install(archive, destination, manifest, expected, limit=MAX_UNPACKED_BYTES):
    if any(manifest.get(name) != value for name, value in expected.items()):
        raise ValueError("Unexpected public cache snapshot provenance")
    if manifest.get("archive_sha256") != file_sha256(archive):
        raise ValueError("Public cache snapshot digest mismatch")
    if destination.exists() or destination.is_symlink():
        raise ValueError("Expected an unused cache directory")
    total = 0
    seen = set()
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "cache"
        stage.mkdir()
        with subprocess.Popen(["zstd", "-dc", "--", str(archive)], stdout=subprocess.PIPE) as decompress:
            try:
                with tarfile.open(fileobj=decompress.stdout, mode="r|") as tar:
                    for member in tar:
                        path = PurePosixPath(member.name)
                        if (not path.parts or path.parts[0] not in KINDS or ".." in path.parts
                                or path in seen or not (member.isdir() or member.isreg())):
                            raise ValueError("Unexpected member in public cache snapshot")
                        seen.add(path)
                        out = stage.joinpath(*path.parts)
                        if member.isdir():
                            out.mkdir(parents=True, exist_ok=True)
                            continue
                        total += member.size
                        if total > limit:
                            raise ValueError(f"Public cache snapshot exceeds the {limit}-byte uncompressed size budget")
                        out.parent.mkdir(parents=True, exist_ok=True)
                        with tar.extractfile(member) as content, out.open("xb") as target:
                            shutil.copyfileobj(content, target)
                        os.utime(out, (member.mtime, member.mtime))
                # Some tar generators emit trailing zero blocks beyond the end marker.
                while decompress.stdout.read(1024 * 1024):
                    pass
                if decompress.wait():
                    raise ValueError("Public cache snapshot decompression failed")
            finally:
                if decompress.poll() is None:
                    decompress.kill()
        if not all(any((stage / kind).rglob("*")) for kind in KINDS):
            raise ValueError("Expected non-empty public AC and CAS directories")
        stage.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--toolchain-namespace", required=True)
    args = parser.parse_args()
    install(args.archive, args.destination, json.loads(args.manifest.read_text()), {
        "source_sha": args.source_sha, "toolchain_namespace": args.toolchain_namespace,
        "type": "jerkgram-public-bazel-disk-cache-v1",
    })
