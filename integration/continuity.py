"""Serialized development cache. Reuse the pinned bounded release codec, never a release writer."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / 'tools/jg-build'
sys.path.insert(0, str(TOOLS))
import baseline

REPO = 'ghostbase-sg/jerkgram-telegram-builder'
BRANCH = 'infra/jg2-campaign02-apple'
WORKFLOW = '.github/workflows/jg2-modules.yml'
INSTALLER = TOOLS / 'cache_snapshot.py'
PIN = '1bf94b003f9e4ec959f4b7300a385e85b8978f26f6a174a7c83cb9516220639d'
PARTS = 3

def save(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')

def inventory(root):
    entries = {}
    for kind in ('ac', 'cas'):
        folder = root / kind
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError(kind)
        for file in folder.rglob('*'):
            if file.is_symlink() or not (file.is_file() or file.is_dir()):
                raise ValueError(file)
            if file.is_file():
                entries[str(file.relative_to(root))] = file.stat().st_size
    return entries

def split(root, work, entries):
    # Self-contained generation. Hard links exist only in this run's private scratch.
    sizes = [0] * PARTS
    for kind in ('ac', 'cas'):
        files = sorted((p for p in entries if p.startswith(kind+'/')), key=lambda p: (-entries[p], p))
        if len(files) < PARTS:
            raise ValueError('incomplete cache')
        for n, file in enumerate(files):
            i = n if n < PARTS else sizes.index(min(sizes))
            path = work / str(i) / file
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(root / file, path)
            sizes[i] += entries[file]
    return sizes

def merge(part, root):
    for file in inventory(part):
        path = root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        os.link(part / file, path)  # Reject duplicates, never overwrite.
        (part / file).unlink()

def find_generation(prefix, sha):
    query = urlencode(dict(branch=BRANCH, event='push', status='success', per_page=100))
    page = 1
    api = 'repos/'+REPO+'/actions/'
    while True:
        runs = baseline.gh_json(api+'workflows/jg2-modules.yml/runs?'+query+'&page='+str(page))['workflow_runs']
        for run in runs:
            if run['path'].split('@')[0] != WORKFLOW or run['head_branch'] != BRANCH:
                continue
            if '[jg2-modules]' not in run['head_commit']['message']:
                continue
            items = baseline.gh_json(api+'runs/'+str(run['id'])+'/artifacts?per_page=100')['artifacts']
            key = prefix + str(run['id'])+'-'+str(run['run_attempt'])+'-'
            parts = {a['name']:a for a in items if a['name'].startswith(key) and not a['expired']}
            if not parts:
                continue
            if set(parts) != {key+str(i) for i in range(PARTS)}:
                raise ValueError('incomplete generation')
            comparison = baseline.gh_json('repos/'+REPO+'/compare/'+run['head_sha']+'...'+sha+'?per_page=1')
            if comparison['status'] not in ('ahead', 'identical'):
                raise ValueError('unrelated producer')
            return run, [parts[key+str(i)] for i in range(PARTS)]
        if len(runs) < 100:
            return None
        page += 1

def main(mode):
    env = os.environ
    assert env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_REF'] == 'refs/heads/'+BRANCH
    assert baseline.sha256(INSTALLER) == PIN
    assert baseline.sha256(TOOLS/'baseline.py') == '5e99257217014f7f9dae0d7f3a2561555378665a6aaf0753e2c12c19d77bb637'
    work = Path(env['CAMPAIGN_SCRATCH'])
    evidence = Path(env['CAMPAIGN_EVIDENCE'])
    root = work/'seed'
    b0 = baseline.read_json(evidence/'b0.json')['checks']
    config = dict(toolchain=b0['toolchain'], official=b0['official'], pins=b0['gitlinks'],
                  namespace=env['TOOLCHAIN_NAMESPACE'], parts=PARTS,
                  route=baseline.sha256(HERE/'modules.py'), prepare=baseline.sha256(HERE.parent/'campaign02/prepare.py'))
    fingerprint = hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()
    prefix = 'jg2-dev-v1-'+fingerprint+'-'
    sha = env['GITHUB_SHA']
    run_id = env['GITHUB_RUN_ID']
    attempt = env['GITHUB_RUN_ATTEMPT']
    if mode == 'restore':
        start = time.monotonic()
        previous = find_generation(prefix, sha)
        if not previous or previous[0]["id"] != 49006615467:
            raise ValueError("FR09 requires development generation 49006615467")
        receipt = dict(config=config, fingerprint=fingerprint, source='Build202', artifacts=[])
        if previous:
            run, parts = previous
            receipt['source'] = run['id']
            for i, artifact in enumerate(parts):
                assert artifact['digest'].startswith('sha256:') and artifact['workflow_run']['head_sha'] == run['head_sha']
                policy = dict(repository=REPO, source_sha=run['head_sha'], checkout_sha=run['head_sha'],
                              source_run=str(run['id']), source_attempt=str(run['run_attempt']),
                              toolchain_namespace=env['TOOLCHAIN_NAMESPACE'], source_branch=BRANCH,
                              source_workflow=WORKFLOW, producer_job='controls', installer_sha256=PIN,
                              artifact_zip_sha256=artifact['digest'][7:], artifact_id=artifact['id'], artifact_name=artifact['name'])
                part = work/('restore-'+str(i))
                baseline.restore_github(part, policy, INSTALLER)
                merge(part, root)
                receipt['artifacts'].append(policy)
        else:
            subprocess.run(['bash', str(HERE/'seed.sh')],check=True)
        entries = inventory(root)
        save(work/'initial.json', entries)
        receipt.update(files=len(entries), bytes=sum(entries.values()), seconds=time.monotonic()-start)
        save(evidence/'restore.json', receipt)
        with open(env['GITHUB_OUTPUT'],'a') as out:
            print('generation='+prefix+run_id+'-'+attempt, file=out)
    elif mode == 'seal':
        start = time.monotonic()
        result = baseline.read_json(evidence/'modules.json')
        assert result['exit']==0 and result['targets'] and set(result['targets'])=={t for t,ok in result['completed'] if ok}
        initial = baseline.read_json(work/'initial.json')
        entries = inventory(root)
        if not initial.keys() <= entries.keys():
            raise ValueError('cache lost entries during build')
        producer = dict(source_run=run_id, source_attempt=attempt, source_sha=sha, checkout_sha=sha,
                        toolchain_namespace=env['TOOLCHAIN_NAMESPACE'], development=fingerprint)
        save(work/'producer.json', producer)
        sizes = split(root, work/'parts', entries)
        archives = []
        for i in range(PARTS):
            dest = work/('bundle-'+str(i))
            baseline.seal(work/'parts'/str(i),dest,work/'producer.json')
            archives.append((dest/'cache.tar.zst').stat().st_size)
        save(evidence/'seal.json',dict(files=len(entries),new_files=len(entries)-len(initial),bytes=sizes,
                                      compressed=archives,seconds=time.monotonic()-start,producer=producer))
    else:
        raise ValueError(mode)

if __name__ == '__main__':
    main(sys.argv[1])
