#!/usr/bin/env bash
# Use the real Apple SDK and actual source owners, not stub APIs.
set -euo pipefail
root="$1/submodules/TelegramUI/Components/MessageWidget"
sdk=$(xcrun --sdk iphoneos --show-sdk-path)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
flags=(-target arm64-apple-ios15.0 -sdk "$sdk" -parse-as-library -warnings-as-errors)
xcrun swiftc "${flags[@]}" -emit-module -module-name WidgetCoreValues "$root"/WidgetCoreValues/Sources/*.swift -emit-module-path "$scratch/WidgetCoreValues.swiftmodule"
xcrun swiftc "${flags[@]}" -I "$scratch" -emit-module -module-name WidgetExtensionProtocol "$root"/WidgetExtensionProtocol/Sources/*.swift -emit-module-path "$scratch/WidgetExtensionProtocol.swiftmodule"
xcrun swiftc "${flags[@]}" -I "$scratch" -typecheck -module-name MessageWidget "$root/MessageWidget/Sources/MessageWidgetExtensionHost.swift"
echo 'PASS actual iOS15 deployment target typecheck of WidgetExtension host and real dependency modules'
