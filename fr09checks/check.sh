#!/bin/bash
set -euo pipefail
test "$(xcodebuild -version | sed -n '1p')" = 'Xcode 27.1'
xcrun swiftc --version
out=$(mktemp -d "$RUNNER_TEMP/jg2-slices.XXXXXXXX")
src=official/submodules/SSignalKit/SwiftSignalKit/Source
cd functional
shasum -a 256 *.swift
git -C ../official apply --check ../functional/integration.patch
git -C ../official apply ../functional/integration.patch
mkdir "$out/art"
find Images.xcassets -type f -exec shasum -a 256 {} +
xcrun actool --compile "$out/art" --platform iphoneos --minimum-deployment-target 15.0 --target-device iphone --target-device ipad Images.xcassets
test -s "$out/art/Assets.car"
xcrun assetutil --info "$out/art/Assets.car" > "$out/contents.json"
jq -r '.[].Name // empty' "$out/contents.json"
jq -e 'any(.[]; .Name == "Jerkgram/Settings/AboutPlane")' "$out/contents.json"
echo 'PASS actool and namespaced AboutPlane in compiled asset catalog'
xcrun swiftc JerkgramContactReference.swift ContactReferenceTests.swift -o "$out/links"
"$out/links"
xcrun swiftc -emit-library -static -emit-module -module-name SwiftSignalKit -emit-module-path "$out/SwiftSignalKit.swiftmodule" ../"$src"/*.swift -o "$out/libSwiftSignalKit.a"
xcrun swiftc -I "$out" -L "$out" -lSwiftSignalKit -parse-as-library QueuedSignalChecks.swift -o "$out/dispatch"
"$out/dispatch"
xcrun swiftc -I "$out" -L "$out" -lSwiftSignalKit AppIconSelection.swift ThemeFileRead.swift JerkgramSettingsStrings.swift JerkgramMemoryPreference.swift JerkgramMemoryDisplay.swift ComposerInputEcho.swift FunctionalChecks.swift -o "$out/checks"
"$out/checks"
mkdir "$out/ios"
ios=(-sdk "$(xcrun --sdk iphoneos --show-sdk-path)" -target arm64-apple-ios15.0 -parse-as-library -O -whole-module-optimization)
xcrun swiftc "${ios[@]}" -emit-module -module-name SwiftSignalKit -emit-module-path "$out/ios/SwiftSignalKit.swiftmodule" ../"$src"/*.swift
xcrun swiftc "${ios[@]}" -I "$out/ios" -emit-object AppIconSelection.swift ThemeFileRead.swift JerkgramSettingsStrings.swift JerkgramMemoryPreference.swift JerkgramMemoryDisplay.swift JerkgramContactReference.swift -o "$out/ios/Functional.o"
file "$out/ios/Functional.o"
git -C ../official diff --name-only | while IFS= read -r source; do
    xcrun swiftc -frontend -parse -target arm64-apple-ios15.0 "../official/$source"
    echo "PARSED $source"
done

# Run the Foundation-only suites exactly as committed, in a disposable host package.
host="$out/host"
mkdir -p "$host/Sources/SettingsUI" "$host/Tests/Controls"
mkdir -p "$host/Sources/LegacyMediaPickerUI"
cp PreparedDocumentExport.swift "$host/Sources/LegacyMediaPickerUI/"
cp PreparedDocumentExportTests.swift "$host/Tests/Controls/"
mkdir -p "$host/Sources/StorageUsageScreen" "$host/Sources/TelegramUIPreferences" "$host/Sources/SwiftSignalKit"
cp ../"$src"/*.swift "$host/Sources/SwiftSignalKit/"
cp StorageUsagePresentation.swift "$host/Sources/StorageUsageScreen/"
cp JerkgramMessageSecondsPreference.swift JerkgramGroupVisibility.swift "$host/Sources/TelegramUIPreferences/"
cp JerkgramSettingsStrings.swift JerkgramUsagePreference.swift JerkgramPerformanceStatistics.swift "$host/Sources/SettingsUI/"
cp JerkgramUsagePreferenceTests.swift JerkgramPerformanceStatisticsTests.swift JerkgramMessageSecondsPreferenceTests.swift StorageUsagePresentationTests.swift "$host/Tests/Controls/"
cp ComposerInputEcho.swift ComposerInputEchoTests.swift JerkgramSettingsStringsTests.swift "$host/Tests/Controls/"
cat > "$host/Package.swift" <<'SWIFT'
// swift-tools-version: 5.9
import PackageDescription
let package = Package(name: "HostControls", platforms: [.macOS(.v13)], targets: [
    .target(name: "SettingsUI", dependencies: ["SwiftSignalKit"]),
    .target(name: "LegacyMediaPickerUI"),
    .target(name: "SwiftSignalKit"),
    .target(name: "StorageUsageScreen"),
    .target(name: "TelegramUIPreferences", dependencies: ["SwiftSignalKit"]),
    .testTarget(name: "Controls", dependencies: ["SettingsUI", "LegacyMediaPickerUI", "StorageUsageScreen", "TelegramUIPreferences", "SwiftSignalKit"])
])
SWIFT
xcrun swift test --package-path "$host"
xcrun swiftc -emit-library -static -emit-module -module-name Camera -emit-module-path "$out/Camera.swiftmodule" CameraAudioWriterFormat.swift -o "$out/libCamera.a"
xcrun swiftc -I "$out" -L "$out" -lSwiftSignalKit -lCamera CameraAudioEncoding.swift JerkgramGlassPreference.swift JerkgramPreferenceMigration.swift PlaybackAndWriterChecks.swift -o "$out/media"
"$out/media"
xcrun swiftc JerkgramUpdateMetadataDownload.swift UpdateMetadataChecks.swift -o "$out/metadata"
"$out/metadata"
