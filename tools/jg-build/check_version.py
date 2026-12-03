"""Check vendored infrastructure against the lock at a trusted canonical ref."""
import argparse
import hashlib
import json
from pathlib import Path


def check(directory, lock):
    required_files = {"build.py", "evidence.py", "profile_report.py"}
    if lock.get("schema") != 1 or set(lock.get("sha256", {})) != required_files:
        raise ValueError("Invalid shared infrastructure lock")
    for name in sorted(required_files):
        actual = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        if actual != lock["sha256"][name]:
            raise ValueError(f"Infrastructure {lock['version']} checksum mismatch: {name}")
    return lock["version"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    print("Validated Jerkgram build infrastructure " + check(args.directory, json.loads(args.lock.read_text())))
