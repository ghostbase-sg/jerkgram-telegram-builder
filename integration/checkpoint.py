"""Preserve local Bazel outputs after diagnostics. Never publish as an accepted generation."""
from pathlib import Path
import hashlib
import os
import shutil
import sys
import time
import tempfile
if __package__:
    from . import continuity as cache
else:
    import continuity as cache
BRANCH, REPO, HERE = cache.BRANCH, cache.REPO, cache.HERE
baseline, inventory, production_inventory = cache.baseline, cache.inventory, cache.production_inventory
save, PIN, INSTALLER = cache.save, cache.PIN, cache.INSTALLER
require = cache.proof.require


def authorized(route, pin, sha):
    # A failed job may yield useful, successful Bazel actions. Allow only an
    # explicitly reviewed archive. Never discover a checkpoint by name.
    meta = pin['meta']
    run_id = int(meta['source_run'])
    producer = meta['source_sha']
    api = 'repos/'+REPO+'/'
    actions = api+'actions/'
    run = baseline.gh_json(actions+f'runs/{run_id}/attempts/1')
    job = baseline.gh_json(actions+f"jobs/{pin['job']}")
    item = baseline.gh_json(actions+f"artifacts/{pin['id']}")
    branch = item['workflow_run']
    require(meta['route']==route and meta['accepted'] is False and meta['source_attempt']=='1'
            and meta['checkout_sha']==producer and run['id']==run_id and run['event']=='push'
            and run['workflow_id']==451043135 and run['path']==cache.WORKFLOW
            and run['repository']['full_name']==run['head_repository']['full_name']==REPO
            and '[jg2-modules]' in run['head_commit']['message']
            and job['name']==('controls' if route=='production' else 'simulator')
            and job['id']==pin['job'] and job['run_id']==branch['id']==run_id
            and job['status']==run['status']=='completed' and job['run_attempt']==run['run_attempt']==1
            and job['head_sha']==run['head_sha']==branch['head_sha']==producer
            and job['head_branch']==run['head_branch']==branch['head_branch']==BRANCH
            and branch['repository_id']==branch['head_repository_id']==1237883391
            and item['name']==f'jg2-recovery-{route}-{run_id}-1' and item['expired'] is False
            and item['size_in_bytes']==pin['size'] and item['id']==pin['id']
            and item['digest']=='sha256:'+pin['sha256'], 'wrong recovery provenance')
    steps = ['B0 — public Official pin, toolchain and dependencies']
    if route=='production':
        steps.append('Restore pinned production cache after verifying every part')
    steps.extend(['Collect original compiler and test evidence','Seal isolated recovery checkpoint',
                  'Preserve isolated recovery checkpoint','Retain evidence even on a failed check'
                  if route=='production' else 'Retain simulator evidence independently'])
    require([s['name'] for s in job['steps'] if s['name'] in steps]==steps
            and all(s['status']=='completed' and s['conclusion']=='success'
                    for s in job['steps'] if s['name'] in steps), 'unsealed checkpoint')
    comparison = baseline.gh_json(api+'compare/'+producer+'...'+sha+'?per_page=1')
    require(comparison['status'] in ('ahead','identical'),'unrelated recovery producer')


def install(route, pin, archive, dest, parent):
    meta = pin['meta']
    require(meta['route']==route and meta['accepted'] is False and archive.stat().st_size==pin['size'],
            'wrong recovery route or size')
    if route=='production':
        require(parent['source']==meta['parent']['run'] and parent['inventory']==meta['parent']['inventory'],
                'wrong recovery parent')
    else:
        require(route=='simulator' and not dest.exists() and meta['parent'] is None, 'unexpected simulator parent')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        bundle, layer = Path(tmp)/'bundle', Path(tmp)/'layer'
        bundle.mkdir()
        baseline.unpack_verified(archive,bundle,pin['sha256'])
        manifest = cache.proof.artifacts.load(bundle/'cache.json')
        require({k:v for k,v in manifest.items() if k not in ('archive_sha256','type')}==meta,
                'wrong recovery environment')
        baseline.restore(bundle,layer,dict(meta,installer_sha256=PIN),INSTALLER)
        shared = {} if route=='production' else None
        if route=='production':
            initial = inventory(dest)
            changed = inventory(layer)
            require(all(name in changed for name in initial if name.startswith('ac/')) and
                    not any(name in initial for name in changed if name.startswith('cas/')), 'incomplete delta')
            # The parent is immutable. Only publish the combined directory after
            # validating every digest and reference against the reviewed result.
            for name in initial:
                if name.startswith('cas/'):
                    path = layer/name
                    path.parent.mkdir(parents=True,exist_ok=True)
                    os.link(dest/name,path)
            require(production_inventory(dest,initial,shared=shared)==parent['inventory'], 'wrong parent inventory')
        require(production_inventory(layer,inventory(layer),shared=shared)==meta['inventory'], 'wrong recovery inventory')
        if route=='production':
            dest.rename(Path(tmp)/'parent')
        layer.rename(dest)


def recover(route, dest, parent, evidence):
    env = os.environ
    source = HERE/'recovery.json'
    require(__debug__ and env['GITHUB_REPOSITORY']==REPO and env['GITHUB_REF']=='refs/heads/'+BRANCH
            and baseline.sha256(source)=='05967f999137036ca5eda2dfdea52b0f10779eadb753f1677acfba7d41240b68'
            and baseline.sha256(INSTALLER)==PIN and
            baseline.sha256(cache.TOOLS/'baseline.py')=='5e99257217014f7f9dae0d7f3a2561555378665a6aaf0753e2c12c19d77bb637',
            'unreviewed checkpoint settings')
    pin = cache.proof.artifacts.load(source)[route]
    meta = pin['meta']
    require(meta['environment']==baseline.sha256(evidence/'b0.json') and
            meta['toolchain_namespace']==env['TOOLCHAIN_NAMESPACE'], 'incompatible recovery toolchain')
    start = time.monotonic()
    authorized(route,pin,env['GITHUB_SHA'])
    checked = time.monotonic()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        archive = Path(tmp)/'artifact.zip'
        cache.download_pinned(archive,route,pin['id'],pin['size'])
        downloaded = time.monotonic()
        install(route,pin,archive,dest,parent)
    receipt = dict(source=meta['source_run'], artifact=pin['id'], sha256=pin['sha256'],
                   download=downloaded-checked,verify_install=time.monotonic()-downloaded,
                   inventory=meta['inventory'], seconds=time.monotonic()-start, accepted=False)
    save(evidence/('restored-'+route+'.json'),receipt)
    return receipt


def simulator_inventory(root, entries):
    # Bazel's cold disk cache can refer to an empty file without storing it.
    # The only computable content is the canonical zero-byte object. Never
    # touch an existing entry and verify the full graph before serialization.
    digest = hashlib.sha256(b'').hexdigest()
    name = f'cas/{digest[:2]}/{digest}'
    if name not in entries:
        path = root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb'):
            pass
        entries[name] = 0
    return production_inventory(root, entries)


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
    data = simulator_inventory(base, entries) if route == 'simulator' else production_inventory(base, entries)
    cache.make_room(work,evidence,base,subset)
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
