#!/usr/bin/env python3
"""Read GitHub Actions timings and compare Bazel public execution logs."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re

ELAPSED = re.compile(r"INFO: Elapsed time: ([0-9.]+)s, Critical Path: ([0-9.]+)s")
PROCESSES = re.compile(r"INFO: (\d+) process(?:es)?: (.+)\.$")
FIRST_ERROR = re.compile(r"(?:fatal error:|\.swift:\d+:\d+: error:|ERROR: .+ failed:)")


def bazel_metrics(lines):
    invocations = []
    current = {}
    for line in lines:
        if match := ELAPSED.search(line):
            if current:
                invocations.append(current)
            elapsed, critical = map(float, match.groups())
            current = {"elapsed_seconds": elapsed, "critical_path_seconds": critical}
        if match := PROCESSES.search(line.strip()):
            stats = {kind: int(count) for count, kind in re.findall(r"(\d+) ([^,]+)", match[2])}
            hits = sum(stats.get(kind, 0) for kind in ("disk cache hit", "remote cache hit"))
            total = int(match[1])
            eligible = total - stats.get("internal", 0)
            current.update(
                processes=total, process_breakdown=stats, spawn_cache_hits=hits,
                executed_spawns=eligible - hits,
                spawn_cache_hit_rate=hits / eligible if eligible else None,
            )
    if current:
        invocations.append(current)
    return invocations


def seconds(start, end):
    return int((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()) if start and end else None


def actions_run(jobs_file, log_file):
    jobs = []
    for job in json.loads(jobs_file.read_text())["jobs"]:
        if job["conclusion"] == "skipped":
            continue
        jobs.append({
            "job_id": job["id"], "name": job["name"], "result": job["conclusion"],
            "seconds": seconds(job["started_at"], job["completed_at"]),
            "steps": [
                {"name": step["name"], "seconds": seconds(step["started_at"], step["completed_at"]),
                 "result": step["conclusion"]}
                for step in job["steps"] if step["conclusion"] != "skipped"
            ],
        })
    log_jobs = {}
    for line in log_file.open(errors="replace"):
        parts = line.rstrip().split("\t", 2)
        if len(parts) != 3:
            continue
        job, _, message = parts
        entry = log_jobs.setdefault(job, {"summary_lines": [], "restored_keys": [], "saved_keys": []})
        if ELAPSED.search(message) or PROCESSES.search(message):
            entry["summary_lines"].append(message)
        if " Cache restored from key: " in message:
            entry["restored_keys"].append(message.split(" Cache restored from key: ", 1)[1])
        if " Cache saved with key: " in message:
            entry["saved_keys"].append(message.split(" Cache saved with key: ", 1)[1])
        if FIRST_ERROR.search(message) and "first_error_utc" not in entry:
            entry["first_error_utc"] = message.split()[0]
    for job in jobs:
        extra = log_jobs.get(job["name"])
        if extra:
            job["bazel"] = bazel_metrics(extra.pop("summary_lines"))
            job.update(extra)
    return jobs


def spawn_identity(record):
    outputs = record.get("listedOutputs", [])
    return record.get("mnemonic", ""), tuple(sorted(outputs))


def index(records):
    unique = {}
    ambiguous = set()
    for record in records:
        key = spawn_identity(record)
        if not key[1]:
            continue
        if key in unique:
            ambiguous.add(key)
        unique[key] = record
    return {key: record for key, record in unique.items() if key not in ambiguous}, ambiguous


def input_signature(record):
    return {item["path"]: (item.get("digest"), item.get("symlinkTargetPath"), item.get("isTool", False))
            for item in record.get("inputs", [])}


def environment(record):
    return {item["name"]: item.get("value", "") for item in record.get("environmentVariables", [])}


def compare(previous, current):
    before, duplicates_before = index(previous)
    after, duplicates_after = index(current)
    duplicates = duplicates_before | duplicates_after
    before_keys = before.keys() - duplicates
    after_keys = after.keys() - duplicates
    result = {
        "ambiguous": len(duplicates), "previous_only": len(before_keys - after_keys),
        "current_only": len(after_keys - before_keys), "reexecuted_with_same_digest": 0,
        "changed": [], "current_by_mnemonic_and_runner": {},
    }
    runners = {}
    for key in sorted(after_keys):
        record = after[key]
        runner = record.get("runner", "unknown")
        runners.setdefault(key[0], Counter())[runner] += 1
        if key not in before_keys:
            continue
        old = before[key]
        previous_digest = old.get("digest", {}).get("hash")
        digest = record.get("digest", {}).get("hash")
        if digest and digest == previous_digest:
            if not record.get("cacheHit") and runner not in ("disk cache hit", "remote cache hit", "unknown"):
                result["reexecuted_with_same_digest"] += 1
            continue
        old_inputs, new_inputs = input_signature(old), input_signature(record)
        inputs = sorted(path for path in old_inputs.keys() | new_inputs.keys()
                        if old_inputs.get(path) != new_inputs.get(path))
        args_changed = old.get("commandArgs", []) != record.get("commandArgs", [])
        env_changed = environment(old) != environment(record)
        platform_changed = old.get("platform") != record.get("platform")
        if inputs or args_changed or env_changed or platform_changed or (digest and previous_digest):
            result["changed"].append({
                "mnemonic": key[0], "output": key[1][0], "runner": runner,
                "changed_inputs": inputs, "argv_changed": args_changed,
                "environment_changed": env_changed, "platform_changed": platform_changed,
                "both_digests_available": bool(digest and previous_digest),
            })
    result["current_by_mnemonic_and_runner"] = runners
    return result


def spawn_records(path, mnemonic=None):
    # Bazel JSON output is a stream of protobuf objects. Some versions indent each object.
    decoder = json.JSONDecoder()
    pending = ""
    with path.open() as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), ""):
            pending = (pending + chunk).lstrip()
            while pending:
                try:
                    record, end = decoder.raw_decode(pending)
                except json.JSONDecodeError:
                    break
                if not mnemonic or record.get("mnemonic") == mnemonic:
                    yield record
                pending = pending[end:].lstrip()
    if pending:
        raise ValueError(f"Incomplete or invalid execution log: {path.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    gh = commands.add_parser("actions")
    gh.add_argument("jobs", type=Path)
    gh.add_argument("log", type=Path)
    spawns = commands.add_parser("compare")
    spawns.add_argument("before", type=Path)
    spawns.add_argument("after", type=Path)
    spawns.add_argument("--mnemonic", help="limit the in-memory comparison to one mnemonic")
    args = parser.parse_args()
    result = (
        actions_run(args.jobs, args.log)
        if args.command == "actions"
        else compare(spawn_records(args.before, args.mnemonic), spawn_records(args.after, args.mnemonic))
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
