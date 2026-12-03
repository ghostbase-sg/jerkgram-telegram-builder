#!/bin/bash
# Use the exact Build190 sources from the original module and thread trials.
# This operates only in a clean experiment checkout on the runner.
set -euo pipefail
cd "$(dirname "$0")/.."
reference=723b226d7e9091ee922d66fc55c90e61c179ef50
git fetch --no-tags --depth 1 origin "$reference"
git restore --source "$reference" --worktree -- \
  patches/settings2-13.5/{candidate.patch,manifest.json} \
  scripts/{materialize_settings2_135.py,settings2_release.py}
bash scripts/prepare_source_settings2_135.sh
python3 -B scripts/materialize_settings2_135.py --packaged-api
git -C work/swiftgram-src submodule sync --recursive
git -C work/swiftgram-src submodule update --init --recursive --depth 1
python3 -B scripts/prepare_jg13_build_rules.py
python3 -B scripts/materialize_settings2_135.py --verify --packaged-api
