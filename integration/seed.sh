set -euo pipefail
repo="repos/$GITHUB_REPOSITORY/actions"
source_run=48142723426
source_sha=e3ca2eb4267cdae1af4e6b830f54a012cb09a235
seed_id=16217205003
seed_digest=f4377adbf798158e697cf0518f3cf1abd1b13ea6ea34755e7b5bf20bac4b6244
gh api "$repo/runs/$source_run/attempts/1" | jq -e --arg sha "$source_sha" --arg repository "$GITHUB_REPOSITORY" '
  .head_sha == $sha and .head_branch == "infra/settings2-build202-product"
  and .repository.full_name == $repository and .head_repository.full_name == $repository
  and (.path | split("@")[0]) == ".github/workflows/settings2-phase1.yml"
  and .event == "push" and .run_attempt == 1 and .status == "completed" and .conclusion == "failure"'
# Build202's compile and full AC/CAS seal succeeded; its separate
# failed DisplayTests job is not a cache validity condition or a runtime PASS.
gh api "$repo/runs/$source_run/attempts/1/jobs?per_page=100" | jq -e '
  any(.jobs[]; .id == 147748468548 and .name == "compile" and .conclusion == "success"
    and any(.steps[]; .name == "Run native preflight before restoring AC/CAS" and .conclusion == "success")
    and any(.steps[]; .name == "Verify native coverage and compile the app once" and .conclusion == "success")
    and any(.steps[]; .name == "Seal complete Build 202 AC/CAS" and .conclusion == "success")
    and any(.steps[]; .name == "Upload baseline independently of GitHub Cache" and .conclusion == "success"))'
gh api "$repo/artifacts/$seed_id" | jq -e --arg sha "$source_sha" --argjson run "$source_run" --arg digest "sha256:$seed_digest" '
  .name == "settings2-build202-release-baseline-1" and .digest == $digest and (.expired | not)
  and .workflow_run.id == $run and .workflow_run.head_sha == $sha'
installer=tools/jg-build/cache_snapshot.py
jq -n --arg ns "$TOOLCHAIN_NAMESPACE" --arg sha "$source_sha" --arg run "$source_run" '
  {source_sha:$sha,checkout_sha:$sha,source_run:$run,source_attempt:"1",
   toolchain_namespace:$ns,installer_sha256:"1bf94b003f9e4ec959f4b7300a385e85b8978f26f6a174a7c83cb9516220639d"}' > "$RUNNER_TEMP/build203-seed-policy.json"
snapshot=$(mktemp -d "$RUNNER_TEMP/settings2-build203-seed.XXXXXX")
mkdir "$snapshot/cache"
gh api "$repo/artifacts/$seed_id/zip" > "$snapshot/cache.zip"
python3 -B - "$snapshot" "$seed_digest" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, "tools/jg-build")
from baseline import unpack_verified
root = Path(sys.argv[1])
unpack_verified(root / "cache.zip", root / "cache", sys.argv[2])
(root / "cache.zip").unlink()
PY
python3 -B tools/jg-build/baseline.py restore "$snapshot/cache" "$SETTINGS2_RELEASE_CACHE" \
  "$RUNNER_TEMP/build203-seed-policy.json" --installer "$installer"
python3 -B -c 'from pathlib import Path; import sys; (Path(sys.argv[1]) / "cache" / "cache.tar.zst").unlink()' "$snapshot"
test -d "$SETTINGS2_RELEASE_CACHE/cas"
test -d "$SETTINGS2_RELEASE_CACHE/ac"
