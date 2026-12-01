#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
pin=4334a025cfdfcbf10ed5d98d5f07914797e7c19f
source_root=work/swiftgram-src
# This preparation is used by the clean CI workspace only. Never remove a local symlink.
if [ -e "$source_root" ] || [ -L "$source_root" ]; then
  echo "Expected unused CI source directory" >&2
  exit 1
fi
mkdir -p "$source_root"
git -C "$source_root" init
git -C "$source_root" remote add origin https://github.com/TelegramMessenger/Telegram-iOS.git
git -C "$source_root" fetch --depth 1 origin "$pin"
git -C "$source_root" checkout --detach FETCH_HEAD
test "$(git -C "$source_root" rev-parse HEAD)" = "$pin"
python3 - "$source_root" <<'PY'
import json,sys,subprocess
from pathlib import Path
source=Path(sys.argv[1]);v=json.loads((source/'versions.json').read_text())
assert v['app']=='13.5' and v['xcode']=='27.1' and v['bazel'].split(':')[0]=='9.2.0',v
for path,pin in [('submodules/tlottie/tlottie','92df98dc209bc39b1e567ec74a8c86a0af5239de'),('build-system/bazel-rules/rules_apple','485016eb5b0948cc17307064e7977a6d68e94046')]:
 assert subprocess.check_output(['git','ls-tree','HEAD',path],cwd=source,text=True).split()[:3]==['160000','commit',pin],path
print('Official 13.5 version, toolchain and dependency pins verified')
PY
