"""Preserve local Bazel outputs after diagnostics. Never publish as an accepted generation."""
from pathlib import Path
import hashlib
import os
import shutil
import sys
import re
import stat
import zipfile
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
    raw = pin.get('raw',False)
    prefix = 'jg2-raw-recovery' if raw else 'jg2-recovery'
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
            and job['head_branch']==run['head_branch']==branch['head_branch']==('infra/jg2-foundation-native' if route=='production' or (route=='simulator' and pin['id']==17330337810) else BRANCH)
            and branch['repository_id']==branch['head_repository_id']==1237883391
            and item['name']==f'{prefix}-{route}-{run_id}-1' and item['expired'] is False
            and item['size_in_bytes']==pin['size'] and item['id']==pin['id']
            and item['digest']=='sha256:'+pin['sha256'], 'wrong recovery provenance')
    steps = ['B0 — public Official pin, toolchain and dependencies']
    if route=='production':
        steps.append('Restore pinned production cache after verifying every part')
    steps.append('Collect original compiler and test evidence')
    steps.extend(['Check fallback cache inputs','Stream verified fallback cache'] if raw else
                 ['Seal isolated recovery checkpoint','Preserve isolated recovery checkpoint'])
    steps.append('Retain evidence even on a failed check' if route=='production' else 'Retain simulator evidence independently')
    require([s['name'] for s in job['steps'] if s['name'] in steps]==steps
            and all(s['status']=='completed' and s['conclusion']=='success'
                    for s in job['steps'] if s['name'] in steps), 'unsealed checkpoint')
    comparison = baseline.gh_json(api+'compare/'+producer+'...'+sha+'?per_page=1')
    require(comparison['status'] in ('ahead','identical'),'unrelated recovery producer')


def unpack_fallback(archive, pin, dest):
    """The emergency ZIP contains only checked regular AC/CAS files and metadata."""
    require(baseline.sha256(archive)==pin['sha256'],'fallback digest')
    meta=pin['meta']
    expected=meta['inventory']
    parent=meta['parent']
    files=sum(expected[k]['files'] for k in ('ac','cas'))
    size=sum(expected[k]['bytes'] for k in ('ac','cas'))
    if parent:
        files-=parent['inventory']['cas']['files']
        size-=parent['inventory']['cas']['bytes']
    require(0<files and 0<size<shutil.disk_usage(dest.parent).free,'fallback budget')
    dest.mkdir()
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        require(len(names)==len(set(names))==files+1 and 'cache.json' in names,'fallback inventory')
        for entry in z.infolist():
            name=entry.filename
            mode=stat.S_IFMT(entry.external_attr>>16)
            require(mode in (0,stat.S_IFREG) and not entry.is_dir(),'fallback type')
            if name=='cache.json':
                require(entry.file_size<=16384 and cache.proof.artifacts.equal(
                    cache.proof.artifacts.decode(z.read(entry).decode()),meta),'fallback environment')
                continue
            require(re.fullmatch(r'(?:ac|cas)/[0-9a-f]{2}/[0-9a-f]{64}',name) and
                    name.split('/')[1]==name.split('/')[2][:2] and entry.file_size<=size,'fallback path or length')
            size-=entry.file_size
            path=dest/name
            path.parent.mkdir(parents=True,exist_ok=True)
            with z.open(entry) as src,path.open('xb') as out:
                shutil.copyfileobj(src,out)
            require(path.stat().st_size==entry.file_size,'fallback member length')
    require(size==0,'short fallback')
    # install() checks all bytes, parent links and action references before publication.


def _unpack(route, pin, archive, layer):
    """Private staging only. install() must check the complete AC/CAS graph."""
    meta = pin['meta']
    require(meta['route']==route and meta['accepted'] is False and archive.stat().st_size==pin['size'],
            'wrong recovery route or size')
    if pin.get('raw',False):
        unpack_fallback(archive,pin,layer)
    else:
        with tempfile.TemporaryDirectory(dir=layer.parent) as work:
            bundle = Path(work)
            baseline.unpack_verified(archive,bundle,pin['sha256'])
            manifest = cache.proof.artifacts.load(bundle/'cache.json')
            require({k:v for k,v in manifest.items() if k not in ('archive_sha256','type')}==meta,
                    'wrong recovery environment')
            baseline.restore(bundle,layer,dict(meta,installer_sha256=PIN),INSTALLER)


def install(route, pin, archive, dest, parent):
    meta = pin['meta']
    layered = meta['parent'] is not None
    if layered:
        require(route in ('production','simulator') and parent and parent['source']==meta['parent']['run'] and parent['inventory']==meta['parent']['inventory'],
                'wrong recovery parent')
    else:
        require(route=='simulator' and not dest.exists() and parent is None, 'unexpected simulator parent')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        layer = Path(tmp)/'layer'
        _unpack(route,pin,archive,layer)
        shared = {} if layered else None
        if layered:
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
        merged = inventory(layer)
        require(production_inventory(layer,merged,shared=shared)==meta['inventory'], 'wrong recovery inventory')
        if layered:
            dest.rename(Path(tmp)/'parent')
        layer.rename(dest)
        return merged


def recover(route, dest, parent, evidence):
    env = os.environ
    source = HERE/'recovery.json'
    require(__debug__ and env['GITHUB_REPOSITORY']==REPO and env['GITHUB_REF']=='refs/heads/infra/jg2-foundation-native'
            and baseline.sha256(source)=='674bde58ded13a3565f4d3a8bc765d4e92813d64874e3152529937429d5419f5'
            and baseline.sha256(INSTALLER)==PIN and
            baseline.sha256(cache.TOOLS/'baseline.py')=='5e99257217014f7f9dae0d7f3a2561555378665a6aaf0753e2c12c19d77bb637',
            'unreviewed checkpoint settings')
    pins = cache.proof.artifacts.load(source)
    pin = pins[route]
    if route=='simulator':
        require(parent is None and pin['meta']['parent'] is None, 'expected standalone simulator base')
    delta = pins.get('simulator_delta') if route=='simulator' else None
    receipt, entries = restore_layer(route,pin,dest,parent,evidence,delta=delta)
    if route=='simulator':
        # Keep a single immutable parent. Subsequent deltas include every
        # new blob since that parent, never a chain of expiring layers.
        save(dest.parent/'simulator-initial.json',entries)
    save(evidence/('restored-'+route+'.json'),receipt)
    return receipt


def restore_layer(route,pin,dest,parent,evidence,*,delta=None):
    env = os.environ
    meta = pin['meta']
    require((parent is None)==(meta['parent'] is None), 'wrong layer order')
    require(meta['environment']==baseline.sha256(evidence/'b0.json') and
            meta['toolchain_namespace']==env['TOOLCHAIN_NAMESPACE'], 'incompatible recovery toolchain')
    start = time.monotonic()
    authorized(route,pin,env['GITHUB_SHA'])
    checked = time.monotonic()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        archive = Path(tmp)/'artifact.zip'
        cache.download_pinned(archive,route,pin['id'],pin['size'])
        downloaded = time.monotonic()
        receipt = dict(source=meta['source_run'], artifact=pin['id'], sha256=pin['sha256'],
                       download=downloaded-checked,inventory=meta['inventory'],accepted=False)
        if delta is None:
            entries = install(route,pin,archive,dest,parent)
            receipt['verify_install'] = time.monotonic()-downloaded
        else:
            # Never expose an intermediate cache. Validate the parent and
            # union together after linking so each shared CAS inode is read
            # once. A failed parent, child or merge publishes neither.
            require(route=='simulator' and not dest.exists() and not dest.is_symlink() and parent is None
                    and delta['meta']['parent']==dict(run=receipt['source'],inventory=receipt['inventory']),
                    'unexpected simulator pair')
            stage = Path(tmp)/'base'
            _unpack(route,pin,archive,stage)
            archive.unlink()
            entries = inventory(stage)
            receipt['unpack'] = time.monotonic()-downloaded
            child,_ = restore_layer(route,delta,stage,receipt,evidence)
            stage.rename(dest)
            receipt = dict(child,base=receipt)
    receipt['seconds'] = time.monotonic()-start
    return receipt, entries


def simulator_credit(receipt):
    pins = cache.proof.artifacts.load(HERE/'recovery.json')
    base = pins['simulator']
    pin = pins.get('simulator_delta',base)
    if 'simulator_delta' in pins:
        require(pin['meta']['parent']==dict(run=base['meta']['source_run'],inventory=base['meta']['inventory'])
                and receipt['base']['artifact']==base['id'] and receipt['base']['sha256']==base['sha256']
                and receipt['base']['inventory']==base['meta']['inventory']
                and receipt['base']['source']==base['meta']['source_run']
                and receipt['base']['accepted'] is False,'wrong simulator base')
    else:
        require('base' not in receipt and pin['meta']['parent'] is None,'unexpected simulator layer')
    meta = pin['meta']
    require(receipt['accepted'] is False and receipt['source']==meta['source_run']
            and receipt['sha256']==pin['sha256'] and receipt['artifact']==pin['id']
            and receipt['inventory']==meta['inventory']
            and meta['route']=='simulator', 'wrong simulator cache')
    return sum(meta['inventory'][k]['bytes'] for k in ('ac','cas'))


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


def production_inventory_cas(entries):
    # CAS keys are content hashes. The caller has already rehashed every
    # blob in the final tree, so only check the membership of the base here.
    digest = hashlib.sha256()
    size = count = 0
    for name in sorted(p for p in entries if p.startswith('cas/')):
        digest.update(f"{name} {entries[name]} {name.split('/')[-1]}\n".encode('ascii'))
        size += entries[name]
        count += 1
    return dict(files=count,bytes=size,sha256=digest.hexdigest())


def main(route):
    env = os.environ
    if not __debug__ or env['GITHUB_REPOSITORY'] != REPO or env['GITHUB_REF'] != 'refs/heads/infra/jg2-foundation-native':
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
    restored = evidence/'restored-simulator.json'
    if route=='simulator' and restored.exists():
        receipt = cache.proof.artifacts.load(restored)
        simulator_credit(receipt)
        origin = receipt.get('base',receipt)
        initial = baseline.read_json(work/'simulator-initial.json')
        if initial.keys()<=entries.keys() and production_inventory_cas(initial)==origin['inventory']['cas']:
            candidate = {p:n for p,n in entries.items() if p.startswith('ac/') or p not in initial}
            if data==origin['inventory']:
                save(evidence/'unchanged.json',dict(artifact=origin['artifact'],route=route))
                return
            if any(p.startswith('cas/') for p in candidate):
                parent = dict(run=origin['source'],inventory=origin['inventory'])
                subset = candidate
    verified = time.monotonic()
    output = work/'checkpoint'
    selected = work/'recovery-input'
    # A recovery delta contains all AC entries (including replacements)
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
    # Leave an independently streamable input if space, zstd or the
    # primary upload fails. This marker is emitted only after verification.
    save(evidence/'checkpoint-input.json',dict(meta=meta,files=len(subset),bytes=sum(subset.values())))
    cache.make_room(work,evidence,base,subset)
    baseline.seal(selected,output,work/'recovery.json')
    save(evidence/'checkpoint.json',dict(meta=meta, files=len(subset), bytes=sum(subset.values()),
         compressed=(output/'cache.tar.zst').stat().st_size, seconds=time.monotonic()-start,
         verified=verified-start,pack=time.monotonic()-verified,
         free=shutil.disk_usage(work).free))
    with open(env['GITHUB_OUTPUT'],'a') as out:
        print('ready=yes',file=out)


def fallback(route):
    env=os.environ
    work=Path(env['CAMPAIGN_SCRATCH'])
    evidence=Path(env['CAMPAIGN_EVIDENCE'])
    record=cache.proof.artifacts.load(evidence/'checkpoint-input.json')
    meta=record['meta']
    require(route in ('production','simulator') and route==meta['route'] and meta['accepted'] is False
            and meta['source_sha']==env['GITHUB_SHA'] and meta['source_run']==env['GITHUB_RUN_ID']
            and meta['source_attempt']==env['GITHUB_RUN_ATTEMPT']
            and meta==cache.proof.artifacts.load(work/'recovery.json'), 'unverified fallback')
    base=work/('seed' if route=='production' else 'simulator-cache')
    selected=work/'recovery-input'
    entries=inventory(selected)
    require(set(p.name for p in selected.iterdir())=={'ac','cas'} and
            len(entries)==record['files'] and sum(entries.values())==record['bytes']
            and all((selected/key).samefile(base/key) for key in entries),'incomplete fallback')
    require(production_inventory(base,inventory(base))==meta['inventory'],'changed fallback')
    save(selected/'cache.json',meta)


if __name__ == '__main__':
    if sys.argv[1]=='restore-simulator':
        work=Path(os.environ['CAMPAIGN_SCRATCH'])
        recover('simulator',work/'simulator-cache',None,Path(os.environ['CAMPAIGN_EVIDENCE']))
    elif sys.argv[1]=='fallback':
        fallback(sys.argv[2])
    else:
        main(sys.argv[1])
