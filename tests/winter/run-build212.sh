#!/bin/bash
# Linux, swift:6.2.1-noble already present, system SQLite header, no network.
set -euo pipefail
tests=$(cd "$(dirname "$0")" && pwd)
source_root=$(cd "${1:?pass full Source 212 checkout}" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
python3 -B "$tests/build212_fixtures.py" "$source_root" "$scratch"
git -C "$source_root" diff --name-only 9bdab25588249d9013fa605c27449e2b3badc04f HEAD -- '*.swift' >"$scratch/swiftfiles"
docker run --rm --network none --pull=never --read-only --tmpfs /tmp:exec,size=900m -e HOME=/tmp \
    -v "$source_root:/src:ro" -v "$scratch:/fixtures:ro" -w /src swift:6.2.1-noble bash -eu -c '
    swiftc -frontend -parse $(cat /fixtures/swiftfiles)
    echo PASS all changed Swift files parsed
    for fixture in /fixtures/*.swift; do
        swiftc -swift-version 5 "$fixture" -o /tmp/check
        /tmp/check
    done
    (
        cd /fixtures/sqlite
        clang -c hash.c -o /tmp/hash.o
        swiftc -swift-version 5 -Onone -whole-module-optimization -I . *.swift /tmp/hash.o -Xlinker -l:libsqlite3.so.0 -o /tmp/verify
        /tmp/verify /tmp
        /tmp/verify /tmp --reopen-process
    )
    bash tools/winter/check-trio.sh
    bash tools/winter/check-trio-store.sh
    echo PASS full offline suite
'
