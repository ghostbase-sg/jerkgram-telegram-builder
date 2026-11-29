"""Exercise the pinned rules_apple launcher without compiling or running XCTest."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

template_path, destination, test_filter = sys.argv[1:]
template = Path(template_path).read_text()
prefix = "--destination=platform=ios_simulator,id="
if not destination.startswith(prefix) or not destination.removeprefix(prefix):
    raise SystemExit(f"Unexpected XCTest destination: {destination}")

with tempfile.TemporaryDirectory(prefix="jerkgram-xctest-launcher-") as directory:
    root = Path(directory)
    (root / "Probe.xctest").mkdir()
    stub = root / "capture"
    stub.write_text("""#!/bin/bash
set -e
printf "%s\\0" "$@" > "$PROBE_RUNNER_ARGS"
for arg in "$@"; do
    if [[ "$arg" == --launch_options_json_path=* ]]; then
        cp "${arg#*=}" "$PROBE_RUNNER_ARGS.json"
    fi
done
""")
    stub.chmod(0o755)
    values = dict.fromkeys(re.findall(r"%\(([a-z_]+)\)s", template), "")
    values.update(
        test_bundle_path=str(root / "Probe.xctest"),
        testrunner_binary=str(stub),
        test_env_inherit="()",
        pre_action_binary="/usr/bin/true",
        post_action_binary="/usr/bin/true",
        post_action_determines_exit_code="false",
        create_simulator_action_binary="/usr/bin/false",
        os_version="26.5",
    )
    args_path = root / "args"
    env = {"PATH": os.environ["PATH"], "PROBE_RUNNER_ARGS": str(args_path), "TESTBRIDGE_TEST_ONLY": test_filter}
    launcher = re.sub(r"%\(([a-z_]+)\)s", lambda match: values[match[1]], template)
    subprocess.run(["bash", "-s", "--", destination], input=launcher, text=True, env=env, check=True)
    args = args_path.read_bytes().decode().split("\0")
    expected = ["test", "--platform=ios_simulator", "--id=" + destination.removeprefix(prefix)]
    if not any(args[index:index + 3] == expected for index in range(len(args))):
        raise SystemExit(f"Pinned XCTest launcher did not forward {expected}")
    if any(arg.startswith(("--os_version", "--device_type")) for arg in args):
        raise SystemExit("Launcher unexpectedly used the default runtime or device")
    launch_options = json.loads(args_path.with_suffix(".json").read_text())
    if launch_options.get("tests_to_run") != test_filter.split(","):
        raise SystemExit("Pinned XCTest launcher did not forward both requested suites")
    print(f"Pinned XCTest launcher forwarded {expected[-1]} with ios_simulator")
