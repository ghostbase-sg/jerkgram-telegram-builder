#!/usr/bin/env bash
# One combined source projection, focused native checks and full app target.
set -euo pipefail
cd "$(dirname "$0")/.."
export DEVELOPER_DIR=/Applications/Xcode_27.1.app/Contents/Developer
export USE_BAZEL_VERSION=9.2.0
test "$(xcodebuild -version | sed -n '1p')" = "Xcode 27.1"
product_build=$(python3 -c 'import sys; sys.path.insert(0,"scripts"); from settings2_release import configuration; print(configuration()["build_number"])')
stage=${1:-all}
case "$stage" in
  all) ;;
  --preflight-only|--compile-prepared)
    test "${JG_SETTINGS2_PHASE1:-}" = 1
    ;;
  *) echo "Unexpected build stage: $stage" >&2; exit 1 ;;
esac
[[ $# -le 1 ]]
receipt="$PWD/artifacts/phase1/native-preflight.receipt"
receipt_identity() {
  git rev-parse HEAD
  shasum -a 256 patches/settings2-13.5/candidate.patch | awk '{print $1}'
}
if [[ "$stage" = --compile-prepared ]]; then
  # The preceding stage passed on this exact checkout and source projection.
  # Reverify all owned files before allowing the expensive compile to begin.
  test -f "$receipt"
  test "$(cat "$receipt")" = "$(receipt_identity)"
  python3 -B scripts/settings2_phase1.py work/swiftgram-src --verify-public
else
  if [[ "$stage" = --preflight-only ]]; then
    mkdir -p "$(dirname "$receipt")"
    rm -f "$receipt"
  fi
  if [[ "${JG_SETTINGS2_PHASE1:-}" = 1 ]]; then
    python3 -B scripts/settings2_phase1.py work/swiftgram-src --prepare-public
  else
    python3 scripts/materialize_settings2_135.py
  fi
  python3 tests/run_settings2_native.py --source-root "$PWD/work/swiftgram-src"
  python3 tests/settings2_archive_native/check_bounded_zip.py --source-root "$PWD/work/swiftgram-src"
  python3 tests/settings2_archive_native/check_profile_archive.py --source-root "$PWD/work/swiftgram-src"
  python3 -B tests/verify_time_machine_removal.py --source-root "$PWD/work/swiftgram-src" --projection-manifest patches/settings2-13.5/manifest.json
  python3 -B tests/runtime_recovery/native_key_regression.py "$PWD/work/swiftgram-src/submodules/BuildConfig/Sources/JerkgramNativeKeyFile.c"
  python3 -B tests/runtime_recovery/verify_recovery_wiring.py "$PWD/work/swiftgram-src"
  python3 -B tests/runtime_recovery/verify_ios15_widget_source.py "$PWD/work/swiftgram-src"
  bash tests/runtime_recovery/typecheck_widget_ios15.sh "$PWD/work/swiftgram-src"
  export_lifetime_test=$(mktemp -d "/tmp/jg-export-lifetime.XXXXXX")
  xcrun swiftc -O "$PWD/work/swiftgram-src/submodules/LegacyMediaPickerUI/Sources/DocumentExportLifetime.swift" \
    tests/runtime_recovery/DocumentExportLifetimeHost.swift -o "$export_lifetime_test/test"
  "$export_lifetime_test/test"
  rm -f "$export_lifetime_test/test"
  rmdir "$export_lifetime_test"
  if [[ "$stage" = --preflight-only ]]; then
    receipt_identity > "$receipt"
    exit 0
  fi
fi
cd work/swiftgram-src
git submodule sync --recursive
git submodule update --init --recursive --depth 1
python3 ../../scripts/prepare_jg13_build_rules.py
if [[ "${JG_SETTINGS2_PHASE1:-}" = 1 ]]; then
  if [[ "${JG_SETTINGS2_STORAGE_PROBE:-}" = 1 ]]; then
    python3 -B ../../scripts/settings2_phase1.py "$PWD" --verify-public
    python3 -B ../../scripts/settings2_swift_experiment.py storage "$PWD"
  else
    python3 -B ../../scripts/settings2_phase1.py "$PWD"
  fi
  python3 -B ../../scripts/settings2_phase1.py "$PWD" --verify-public
  exit
fi
compiled_ipa="$PWD/bazel-bin/Telegram/Telegram.ipa"
recovery_script="$PWD/../../scripts/package_settings2.py"
preserve_compiled_ipa() {
  local result=$?
  trap - EXIT
  if [ -f "$compiled_ipa" ]; then
    python3 "$recovery_script" --preserve-only "$compiled_ipa" || true
  fi
  exit "$result"
}
trap preserve_compiled_ipa EXIT
# Stop on the first fatal error so the runner does not continue unrelated actions.
cache_flags=()
if [[ -n "${SETTINGS2_BAZEL_DISK_CACHE:-}" ]]; then
  cache_flags+=("--disk_cache=$SETTINGS2_BAZEL_DISK_CACHE")
fi
"${BAZEL_BIN:-bazelisk}" build "${cache_flags[@]}" \
  -c opt --nokeep_going --ios_multi_cpus=arm64 --check_direct_dependencies=off \
  --experimental_ui_max_stdouterr_bytes=10485760 \
  --//Telegram:disableExtensions=false --//Telegram:disableProvisioningProfiles=true \
  --features=disable_legacy_signing --define=buildNumber="$product_build" //Telegram:Telegram
python3 ../../scripts/materialize_settings2_135.py --source-root "$PWD" --verify
