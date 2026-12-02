#!/usr/bin/env bash
set -euo pipefail
source_dir=${1:?source checkout required}
{
  printf '%s\n' settings2-synthetic-cache-v1 "${USE_BAZEL_VERSION:?Bazel version required}"
  sw_vers
  uname -m
  xcodebuild -version
  xcrun --sdk iphoneos --show-sdk-build-version
  git -C "$source_dir" rev-parse HEAD
  git -C "$source_dir" ls-tree -r HEAD | awk '$1 == "160000"'
  shasum -a 256 "$source_dir"/.bazelrc "$source_dir"/MODULE.bazel* "$source_dir"/versions.json
} | shasum -a 256 | cut -d' ' -f1
