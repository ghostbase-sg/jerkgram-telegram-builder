"""Preserve local Bazel outputs after diagnostics. Never publish as an accepted generation."""
from pathlib import Path
import os
import shutil
import sys
import time
from continuity import (BRANCH, REPO, HERE, baseline, inventory, production_inventory, save, PIN, INSTALLER)


def main(route):
    env = os.environ
    if not __debug__ or env['GITHUB_REPOSITORY'] != REPO or env['GITHUB_REF'] != 'refs/heads/'+BRANCH:
        raise ValueError('unexpected builder')
    if route not in ('production','simulator') or baseline.sha256(INSTALLER) != PIN:
        raise ValueError('unexpected checkpoint route')
    work = Path(env['CAMPAIGN_SCRATCH'])
    evidence = Path(env['CAMPAIGN_EVIDENCE'])
    base = work/('seed' if route == 'production' else 'simulator-cache')
    if not base.is_dir() or not (base/'ac').is_dir():
        return
    start = time.monotonic()
    entries = inventory(base)
    parent = None
    subset = entries
    if route == 'production':
        restore = baseline.read_json(evidence/'restore.json')
        parent = dict(run=restore['source'], inventory=restore['inventory'])
        initial = baseline.read_json(work/'initial.json')
        if not initial.keys() <= entries.keys():
            raise ValueError('incomplete checkpoint')
        subset = {p:n for p,n in entries.items() if p.startswith('ac/') or p not in initial}
        if not any(p.startswith('cas/') for p in subset):
            return
    data = production_inventory(base, entries)
    output = work/'checkpoint'
    selected = work/'recovery-input'
    # A production recovery delta contains all AC entries (including replacements)
    # and only CAS blobs absent from the independently pinned parent.
    for name in subset:
        path = selected/name
        path.parent.mkdir(parents=True, exist_ok=True)
        os.link(base/name, path)
    meta = dict(source_run=env['GITHUB_RUN_ID'], source_attempt=env['GITHUB_RUN_ATTEMPT'],
                source_sha=env['GITHUB_SHA'], checkout_sha=env['GITHUB_SHA'],
                toolchain_namespace=env['TOOLCHAIN_NAMESPACE'], route=route, parent=parent,
                inventory=data, inputs=baseline.sha256(HERE/'source.json'),
                environment=baseline.sha256(evidence/'b0.json'), accepted=False)
    save(work/'recovery.json',meta)
    baseline.seal(selected,output,work/'recovery.json')
    save(evidence/'checkpoint.json',dict(meta=meta, files=len(subset), bytes=sum(subset.values()),
         compressed=(output/'cache.tar.zst').stat().st_size, seconds=time.monotonic()-start,
         free=shutil.disk_usage(work).free))
    with open(env['GITHUB_OUTPUT'],'a') as out:
        print('ready=yes',file=out)


if __name__ == '__main__':
    main(sys.argv[1])
