"""Summarize Bazel critical-path actions and Swift worker spans."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path


def summarize(events):
    critical_threads = {
        (event.get("pid"), event.get("tid"))
        for event in events
        if event.get("ph") == "M" and event.get("name") == "thread_name"
        and event.get("args", {}).get("name") == "Critical Path"
    }
    critical_actions = []
    worker_events = Counter()
    worker_counters = {}
    action_totals = Counter()
    for event in events:
        category = event.get("cat", "").lower()
        name = event.get("name", "")
        args = event.get("args", {})
        mnemonic = args.get("mnemonic")
        duration = event.get("dur", 0) / 1e6
        if event.get("ph") == "X":
            if category == "critical path component" or (
                (event.get("pid"), event.get("tid")) in critical_threads
                and category != "critical path"
            ):
                critical_actions.append({"action": name, "mnemonic": mnemonic, "seconds": duration})
            if mnemonic:
                action_totals[mnemonic] += duration
            if "worker" in category:
                worker_events[category] += duration
        if event.get("ph") == "C" and "worker" in (category + " " + name.lower()):
            counters = worker_counters.setdefault(name, {})
            for key, value in args.items():
                if isinstance(value, (int, float)):
                    counters[key] = max(value, counters.get(key, value))
    return {
        "critical_actions_seconds": round(sum(action["seconds"] for action in critical_actions), 3),
        "longest_critical_actions": sorted(critical_actions, key=lambda a: a["seconds"], reverse=True)[:30],
        "worker_span_seconds": dict(worker_events), "worker_counter_peaks": worker_counters,
        "accumulated_action_event_seconds": dict(action_totals),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    path = parser.parse_args().profile
    read = gzip.open if path.suffix == ".gz" else open
    with read(path, mode="rt") as stream:
        profile = json.load(stream)
    print(json.dumps(summarize(profile["traceEvents"]), indent=2))


if __name__ == "__main__":
    main()
