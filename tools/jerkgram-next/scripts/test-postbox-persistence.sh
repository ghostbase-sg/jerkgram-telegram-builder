#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "$0")/../../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$repo"
postbox=submodules/Postbox/Sources
core=submodules/TelegramCore/Sources
host=tools/jerkgram-next/tests/postbox-persistence
tests=submodules/TelegramCore/Tests/JerkgramPostboxPersistenceTests.swift

# Extract the exact production declarations whose source files also contain
# Apple-only callers. Neither the Codable declarations nor the codec are
# maintained as host copies.
if [[ ${1:-} == --generated ]]; then
    cp /generated/* "$work/"
else
python3 - "$work" "$tests" "${1:-}" <<'PY'
from pathlib import Path
import re
import sys

work = Path(sys.argv[1])
tests = Path(sys.argv[2])
postbox = Path("submodules/Postbox/Sources")
core = Path("submodules/TelegramCore/Sources")
host = Path("tools/jerkgram-next/tests/postbox-persistence")

def excerpt(path, first, last):
    text = path.read_text()
    start = text.index(first)
    return text[start:text.index(last, start)].rstrip() + "\n"

def postbox_source(name, receiver, argument):
    text = (postbox / name).read_text()
    if sys.platform == "linux" or sys.argv[3] == "--docker":
        text = text.replace("NSMutableString()", "NSMutableString(capacity: 0)", 1)
        text = text.replace(f'{receiver}.appendFormat("%02x", {argument})',
                            f'{receiver}.append(String(format: "%02x", {argument}))', 1)
    (work / name).write_text(text)

postbox_source("Coding.swift", "hexString", "UInt(bytes[i])")
postbox_source("ValueBoxKey.swift", "string", "byte")
(work / "PostboxTypes.swift").write_text("import Foundation\n" +
    excerpt(postbox / "Peer.swift", "public struct PeerId:", "public protocol Peer:") +
    excerpt(postbox / "Message.swift", "public struct MessageId:", "public struct MessageIndex:") +
    excerpt(postbox / "LocalSavedTagsTable.swift", "public enum LocalSavedTagsError:", "private struct LocalSavedTagsMetadata"))
(work / "CoreTypes.swift").write_text("import Foundation\nimport Postbox\n" +
    "public struct Namespaces {\n" +
    excerpt(core / "SyncCore/SyncCore_Namespaces.swift", "    public struct Peer {", "    public struct ItemCollection {") + "}\n" +
    excerpt(core / "AccountManager/AccountRecord.swift", "public struct AccountRecordId:", "public func generateAccountRecordId(") +
    excerpt(core / "SyncCore/SyncCore_Namespaces.swift", "public func applicationSpecificPreferencesKey(", "public func applicationSpecificSharedDataKey(") +
    excerpt(core / "Settings/JerkgramVisualBalances.swift", "public enum JerkgramVisualCurrency:", "public extension Account") +
    excerpt(core / "State/JerkgramBotInboxRecovery.swift", "private struct JerkgramBotInboxProgress:", "public enum JerkgramBotInboxRecoveryError:").removeprefix("private "))

# The hashing implementation is the production C code. The unneeded NSData
# overload and ObjC header are the only sections excluded.
hash_c = Path("submodules/MurMurHash32/Sources/MurMurHash32.m").read_text()
start = hash_c.index("int32_t murMurHash32Data(NSData")
end = hash_c.index("int32_t murMurHashString32", start)
(work / "murmur.c").write_text(("#include <stdint.h>\n" + hash_c[hash_c.index("\n"):start] + hash_c[end:]))
(work / "murmur.h").write_text("#include <stdint.h>\nint32_t murMurHashString32(const char *s);\n")
(work / "module.modulemap").write_text('module MurMurHash32 { header "murmur.h" export * }\n')

def suite(path, name):
    methods = re.findall(r"^    func (test\w+)\(", path.read_text(), re.M)
    if not methods:
        raise ValueError(f"{path} contains no XCTest cases")
    return "    testCase([\n" + "".join(f'        ("{method}", {name}.{method}),\n' for method in methods) + "    ]),\n"

(work / "main.swift").write_text("import XCTest\n\nXCTMain([\n" +
    suite(tests, "JerkgramPostboxPersistenceTests") +
    suite(host / "HostTests.swift", "HostNextPersistenceCoverageTests") + "])\n")
PY
fi

if [[ ${1:-} == --docker ]]; then
    chmod -R a+rX "$work"
    docker run --rm --pull=never --network=none --cap-drop=ALL --security-opt=no-new-privileges \
        -v "$repo:/repo:ro" -v "$work:/generated:ro" swift:6.2.1-noble \
        bash /repo/tools/jerkgram-next/scripts/test-postbox-persistence.sh --generated
    exit
fi

swiftc --version | head -1
library_extension=so
if [[ $(uname -s) == Darwin ]]; then
    library_extension=dylib
fi
clang -O2 -c "$work/murmur.c" -o "$work/murmur.o"
swift=(swiftc -O -whole-module-optimization -warnings-as-errors -I "$work" -L "$work")
"${swift[@]}" -enable-testing -emit-module -emit-library -module-name Postbox \
    -emit-module-path "$work/Postbox.swiftmodule" -o "$work/libPostbox.$library_extension" \
    "$work"/{Coding,ValueBoxKey}.swift "$postbox"/{PreferencesEntry,LocalSavedTagInput}.swift \
    "$postbox"/Utils/Encoder/*.swift "$postbox"/Utils/Decoder/*.swift \
    "$work/PostboxTypes.swift" "$host/HostPostbox.swift" "$work/murmur.o"
"${swift[@]}" -lPostbox -enable-testing -emit-module -emit-library -module-name TelegramCore \
    -emit-module-path "$work/TelegramCore.swiftmodule" -o "$work/libTelegramCore.$library_extension" \
    "$work/CoreTypes.swift" "$host/HostTelegramCore.swift" \
    "$core"/Settings/{JerkgramAccountPrivacyStorage,JerkgramPrivacyPolicy,JerkgramProfileMetadata,JerkgramLocalAppearanceSettings,JerkgramDefaultFolderOrder,JerkgramDownloadBoostPolicy,JerkgramSponsoredContentPolicy,JerkgramProductPolicies,JerkgramBotHistoryCursor}.swift \
    "$core"/JerkgramArchive/{JerkgramArchiveRetention,JerkgramMessageArchive}.swift
"${swift[@]}" -lPostbox -lTelegramCore -Xlinker -rpath -Xlinker "$work" \
    "$tests" "$host/HostTests.swift" "$work/main.swift" -o "$work/persistence-tests"
"$work/persistence-tests"
