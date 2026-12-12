#!/bin/bash
set -euo pipefail
tests=$(cd "$(dirname "$0")" && pwd)
cd "${1:?pass materialized source directory}"
S=submodules/SettingsUI/Sources
U=submodules/TelegramUI/Sources
docker run --rm --network none --pull=never --read-only --tmpfs /tmp:exec,size=700m \
    -e HOME=/tmp -e WINTER_ISOLATED_TEST=1 \
    -v "$PWD/$S/Jerkgram:/winter/settings:ro" \
    -v "$PWD/$S/GhostBase/GhostBaseSettingsController.swift:/winter/settingsRoot.swift:ro" \
    -v "$PWD/submodules/TelegramPresentationData/Sources/JerkgramStrings.swift:/winter/strings.swift:ro" \
    -v "$PWD/submodules/WallpaperBackgroundNode/Sources:/winter/wallpaper:ro" \
    -v "$PWD/$U:/winter/ui:ro" \
    -v "$PWD/submodules/SSignalKit/SwiftSignalKit/Source:/winter/ssk:ro" \
    -v "$tests:/winter/tests:ro" -w /winter swift:6.2.1-noble bash tests/check.sh
