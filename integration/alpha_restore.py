"""Restore the original full device generation plus the verified Alpha 204 delta."""
import os
from pathlib import Path
import tempfile
import time
if __package__:
    from . import checkpoint, alpha_package as package
else:
    import checkpoint
    import alpha_package as package

cache, baseline, require = checkpoint.cache, checkpoint.baseline, checkpoint.require
HERE = checkpoint.HERE
SOURCE = HERE/'alpha-cache.json'


def authorize(pin, producer, run, job, source, item, comparison):
    package.authorize(producer,run,job,source)
    meta = pin['meta']
    require(run['workflow_id']==454798548 and '[jg2-alpha-build]' in run['head_commit']['message']
            and meta['source_run']==str(producer['run']) and meta['source_attempt']=='1'
            and meta['source_sha']==meta['checkout_sha']==producer['builder']
            and pin['job']==job['id'] and item['workflow_run']==source['workflow_run']
            and item['id']==pin['id'] and item['size_in_bytes']==pin['size'] and item['expired'] is False
            and item['digest']=='sha256:'+pin['sha256']
            and item['name']==f"jg2-alpha-cache-{producer['run']}-1"
            and comparison['status']=='ahead','unverified Alpha cache producer')
    names = ['Seal isolated recovery checkpoint','Preserve isolated recovery checkpoint']
    steps = [s for s in job['steps'] if s['name'] in names]
    require([s['name'] for s in steps]==names and all(s['status']=='completed' and s['conclusion']=='success'
            for s in steps),'missing Alpha checkpoint')


def main():
    env = os.environ
    require(__debug__ and env.get('JG2_CACHE_SET')=='full' and env.get('JG2_CACHE_RUN')=='49396373939'
            and not env.get('JG2_RECOVER') and env['GITHUB_REPOSITORY']==cache.REPO
            and env['GITHUB_REF']=='refs/heads/'+cache.BRANCH and baseline.sha256(SOURCE)=='c252099a28365f081d7b8de2fa48fd30e5a5f00eb350684ac9febd866c7b1426',
            'unreviewed Alpha restore')
    start = time.monotonic()
    evidence = Path(env['CAMPAIGN_EVIDENCE'])
    work = Path(env['CAMPAIGN_SCRATCH'])
    pin = cache.proof.artifacts.load(SOURCE)
    meta = pin['meta']
    require(meta['environment']==baseline.sha256(evidence/'b0.json') and
            meta['inputs']==baseline.sha256(HERE/'source.json') and
            meta['toolchain_namespace']==env['TOOLCHAIN_NAMESPACE'],'incompatible Alpha environment')
    producer = cache.proof.artifacts.load(HERE/'alpha-204.json')
    api = 'repos/'+cache.REPO+'/'
    actions = api+'actions/'
    authorize(pin,producer,baseline.gh_json(actions+f"runs/{producer['run']}/attempts/1"),
              baseline.gh_json(actions+f"jobs/{pin['job']}"),baseline.gh_json(actions+f"artifacts/{producer['id']}"),
              baseline.gh_json(actions+f"artifacts/{pin['id']}"),
              baseline.gh_json(api+'compare/'+producer['builder']+'...'+env['GITHUB_SHA']+'?per_page=1'))
    # Retain initial.json from the full parent so a new checkpoint includes
    # every additional blob, independent of the lifetime of this increment.
    cache.main('restore')
    receipt = cache.proof.artifacts.load(evidence/'restore.json')
    root = work/'seed'
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        archive = Path(tmp)/'alpha.zip'
        before = time.monotonic()
        cache.download_pinned(archive,'production',pin['id'],pin['size'])
        downloaded = time.monotonic()
        entries = checkpoint.install('production',pin,archive,root,receipt)
        after = time.monotonic()
    child = dict(source=meta['source_run'],artifact=pin['id'],sha256=pin['sha256'],inventory=meta['inventory'],
                 accepted=False,download=downloaded-before,verify_install=after-downloaded,seconds=after-before)
    receipt.update(recovery=child,files=len(entries),bytes=sum(entries.values()),seconds=time.monotonic()-start)
    cache.save(evidence/'restored-production.json',child)
    cache.save(evidence/'restore.json',receipt)
    print('Verified Alpha actions and CAS',len(entries),receipt['bytes'])


if __name__=='__main__':
    main()
