#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
swiftc_bin=${SWIFTC:-swiftc}
"$swiftc_bin" -version
"$swiftc_bin" -warnings-as-errors \
  "$repo/submodules/TelegramCore/Sources/Settings/JerkgramSponsoredContentPolicy.swift" \
  "$repo/submodules/TelegramCore/Sources/Settings/JerkgramPrivacyPolicy.swift" \
  "$repo/submodules/TelegramCore/Sources/Settings/JerkgramProductPolicies.swift" \
  "$repo/submodules/Postbox/Sources/LocalSavedTagInput.swift" \
  "$repo/submodules/TelegramCore/Sources/JerkgramArchive/JerkgramMessageArchive.swift" \
  "$repo/submodules/TelegramCore/Sources/JerkgramArchive/JerkgramArchiveRetention.swift" \
  "$repo/submodules/TelegramCore/Sources/JerkgramArchive/JerkgramArchiveMediaFiles.swift" \
  "$repo/tools/jerkgram-next/tests/portable-swift/ArchiveChecks.swift" \
  "$repo/tools/jerkgram-next/tests/portable-swift/ProductPolicyChecks.swift" \
  "$repo/tools/jerkgram-next/tests/portable-swift/main.swift" -o "$temp/probes"
"$temp/probes"
