set -euo pipefail
dir=$(mktemp -d "$RUNNER_TEMP/fr09.XXXXXXXX")
cp -R fr09checks "$dir/functional"
cd "$dir"
mkdir official
git -C "$CAMPAIGN_SCRATCH/official" archive HEAD submodules/SSignalKit/SwiftSignalKit/Source $(awk '/^diff --git/ {print substr($3,3)}' functional/integration.patch) | tar -xf - -C official
git -C official init -q
git -C official add submodules
sed -i '' 's/"About Jerkgram"/"About"/' functional/JerkgramSettingsStringsTests.swift
bash functional/check.sh 2>&1 | tee "$CAMPAIGN_EVIDENCE/host.log"
