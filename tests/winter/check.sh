#!/bin/bash
set -euo pipefail
swiftc --version
# Use the actual Settings 2 language normalization and Winter extension in Linux.
{
    echo 'import Foundation'
    sed -n '/^public struct JerkgramStrings {/ , /public func text(/ { /public func text(/!p; }' strings.swift
    echo '}'
    sed -n '/^extension JerkgramStrings {/,/^}/p' settings/WinterSettingsController.swift
} >/tmp/Strings.swift
swiftc -frontend -parse ui/{ChatControllerNode,WinterChatSnow,WinterSnowPolicy}.swift settings/{WinterSettings,WinterPreferences,WinterSettingsController}.swift settingsRoot.swift strings.swift
sed -n "1,25p" ssk/Signal_Dispatch.swift >/tmp/Deliver.swift
(echo "import CoreFoundation"; cat ssk/Signal_Meta.swift) >/tmp/Meta.swift
swiftc -emit-module -emit-library -module-name SwiftSignalKit ssk/{Atomic,Bag,Disposable,Promise,Signal,Subscriber,Signal_Single,Signal_Take,Queue,Signal_Mapping,Signal_Combine}.swift /tmp/Meta.swift /tmp/Deliver.swift -o /tmp/libSwiftSignalKit.so
sed -E "/^import (UIKit|ImageIO|AccountContext|AppBundle|SettingsUI|TelegramPresentationData|TelegramUIPreferences)$/d" ui/WinterChatSnow.swift >/tmp/Renderer.swift
cat settings/WinterPreferences.swift tests/StoreFence.inc > /tmp/Preferences.swift
swiftc -warnings-as-errors -I /tmp -L /tmp -lSwiftSignalKit settings/WinterSettings.swift /tmp/Strings.swift /tmp/Preferences.swift ui/WinterSnowPolicy.swift /tmp/Renderer.swift tests/RendererDoubles.swift tests/main.swift -o /tmp/check
LD_LIBRARY_PATH=/tmp /tmp/check
LD_LIBRARY_PATH=/tmp /tmp/check --reopen
LD_LIBRARY_PATH=/tmp /tmp/check --bootstrap
swiftc -warnings-as-errors -I /tmp -emit-module -module-name SettingsUI settings/{WinterSettings,WinterPreferences}.swift -emit-module-path /tmp/SettingsUI.swiftmodule
(echo "import SettingsUI"; cat /tmp/Renderer.swift) >/tmp/imports.swift
swiftc -warnings-as-errors -I /tmp -typecheck ui/WinterSnowPolicy.swift /tmp/imports.swift tests/RendererDoubles.swift
echo "PASS SettingsUI module boundary (Linux subset)"
export LD_LIBRARY_PATH=/tmp
/tmp/check --r1
/tmp/check --r1-reopen
swiftc -warnings-as-errors -I /tmp -L /tmp -lSwiftSignalKit -emit-library -emit-module -module-name SettingsUI settings/{WinterSettings,WinterPreferences}.swift -o /tmp/libSettingsUI.so
swiftc -warnings-as-errors -I /tmp -L /tmp -lSwiftSignalKit -lSettingsUI tests/R1Client.swift -o /tmp/r1client
for mode in early chat reverse; do
    /tmp/r1client "$mode"
    /tmp/r1client reopen
done
