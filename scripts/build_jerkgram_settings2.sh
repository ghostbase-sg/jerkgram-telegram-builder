#!/usr/bin/env bash
# One combined source projection, focused native checks and full app target.
set -euo pipefail
cd "$(dirname "$0")/.."
export DEVELOPER_DIR=/Applications/Xcode_27.1.app/Contents/Developer
export USE_BAZEL_VERSION=9.2.0
test "$(xcodebuild -version | sed -n '1p')" = "Xcode 27.1"
product_build=$(python3 -c 'import sys; sys.path.insert(0,"scripts"); from settings2_release import configuration; print(configuration()["build_number"])')
python3 scripts/materialize_jg132_product.py
python3 scripts/apply_jerkgram_analytics_v3.py
JERKGRAM_SOURCE_ROOT="$PWD/work/swiftgram-src" python3 scripts/apply_jerkgram_profile_observer_v1.py
python3 scripts/jerkgram_settings2_stages.py
python3 tests/check_settings2_build189.py --source-root "$PWD/work/swiftgram-src"
python3 tests/run_settings2_native.py --source-root "$PWD/work/swiftgram-src"
python3 tests/settings2_archive_native/check_bounded_zip.py --source-root "$PWD/work/swiftgram-src"
python3 tests/settings2_archive_native/check_profile_archive.py --source-root "$PWD/work/swiftgram-src"
python3 scripts/pin_jg13_dependencies.py
cd work/swiftgram-src
git submodule sync --recursive
git submodule update --init --recursive --depth 1
python3 ../../scripts/pin_jg13_dependencies.py --verify
python3 ../../scripts/prepare_jg13_build_rules.py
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
"${BAZEL_BIN:-bazelisk}" build \
  -c opt --keep_going --ios_multi_cpus=arm64 --check_direct_dependencies=off \
  --experimental_ui_max_stdouterr_bytes=10485760 \
  --//Telegram:disableExtensions=false --//Telegram:disableProvisioningProfiles=true \
  --features=disable_legacy_signing --define=buildNumber="$product_build" //Telegram:Telegram
python3 ../../scripts/jerkgram_settings2_stages.py --source-root "$PWD" --verify
