#!/bin/bash
# Keep the consumer executable pinned by the original, independently pinned
# receipt. The 214 reader predates the higher v2 producer budget.
set -euo pipefail
policy=$1
destination=$2
reader=tools/jg-build/winter_cache.py
digest=$(jq -er '.installer_sha256 | select(test("^[a-f0-9]{64}$"))' "$policy")
if [[ "$digest" == d2167210ce9ca5b688f39db7c52942c761729bad515c8620cf12e5b2ba7f10ed ]]; then
  parent=234c7fd8e533a1134e5ecd9b69be56ad931e47d5
  jq -e --arg sha "$parent" '.artifact_id == 17365544943 and .source_sha == $sha and .checkout_sha == $sha' "$policy" >/dev/null
  git merge-base --is-ancestor "$parent" HEAD
  tmp=$(mktemp -d "$RUNNER_TEMP/reader214.XXXXXXXX")
  for file in winter_cache.py baseline.py cache_snapshot.py; do
    git show "$parent:tools/jg-build/$file" > "$tmp/$file"
  done
  reader="$tmp/winter_cache.py"
fi
printf '%s  %s\n' "$digest" "$reader" | shasum -a 256 -c -
python3 -B "$reader" fetch "$policy" "$destination"
