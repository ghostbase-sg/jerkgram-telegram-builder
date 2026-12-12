#!/bin/bash
set -euo pipefail
test "$(xcodebuild -version | head -1)" = 'Xcode 27.1'
xcrun swiftc --version
out=$(mktemp -d "$RUNNER_TEMP/jg2-slices.XXXXXXXX")
src=official/submodules/SSignalKit/SwiftSignalKit/Source
cd functional
shasum -a 256 *.swift
xcrun swiftc JerkgramContactReference.swift ContactReferenceTests.swift -o "$out/links"
"$out/links"
xcrun swiftc -emit-library -static -emit-module -module-name SwiftSignalKit -emit-module-path "$out/SwiftSignalKit.swiftmodule" ../"$src"/*.swift -o "$out/libSwiftSignalKit.a"
xcrun swiftc -I "$out" -L "$out" -lSwiftSignalKit JerkgramSettingsStrings.swift JerkgramMemoryPreference.swift JerkgramMemoryDisplay.swift ComposerInputEcho.swift FunctionalChecks.swift -o "$out/checks"
"$out/checks"
mkdir "$out/ios"
ios=(-sdk "$(xcrun --sdk iphoneos --show-sdk-path)" -target arm64-apple-ios15.0 -parse-as-library -O -whole-module-optimization)
xcrun swiftc "${ios[@]}" -emit-module -module-name SwiftSignalKit -emit-module-path "$out/ios/SwiftSignalKit.swiftmodule" ../"$src"/*.swift
xcrun swiftc "${ios[@]}" -I "$out/ios" -emit-object JerkgramSettingsStrings.swift JerkgramMemoryPreference.swift JerkgramMemoryDisplay.swift JerkgramContactReference.swift -o "$out/ios/Functional.o"
file "$out/ios/Functional.o"
git -C ../official apply --check ../functional/integration.patch
git -C ../official apply ../functional/integration.patch
git -C ../official diff --name-only | while IFS= read -r source; do
    xcrun swiftc -frontend -parse -target arm64-apple-ios15.0 "../official/$source"
    echo "PARSED $source"
done
