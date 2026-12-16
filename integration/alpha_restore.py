"""Restore the original full device generation plus the partial Alpha 206 delta."""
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


def authorize(pin, run, job, item, comparison, evidence):
    # This producer did not build an application. Reuse only Bazel actions
    # in the sealed, fully verified delta. Never infer a successful target.
    meta = pin['meta']
    origin = item['workflow_run']
    expected = pin['evidence']
    require(meta['route']=='production' and meta['accepted'] is False
            and meta['source_attempt']=='1' and meta['source_run']=='49750140212'
            and run['id']==job['run_id']==origin['id']==int(meta['source_run'])
            and run['run_attempt']==job['run_attempt']==1 and job['name']=='alpha' and pin['job']==job['id']
            and run['event']=='push' and run['workflow_id']==454798548 and run['path']==package.WORKFLOW
            and '[jg2-alpha-build]' in run['head_commit']['message']
            and run['repository']['full_name']==run['head_repository']['full_name']==cache.REPO
            and run['head_branch']==job['head_branch']==origin['head_branch']==cache.BRANCH
            and run['head_sha']==job['head_sha']==origin['head_sha']==meta['source_sha']==meta['checkout_sha']
            and origin['repository_id']==origin['head_repository_id']==1237883391
            and job['status']==run['status']=='completed' and job['conclusion']==run['conclusion']=='failure'
            and item['name']==f"jg2-alpha-cache-{run['id']}-1" and item['expired'] is False
            and item['id']==pin['id'] and item['size_in_bytes']==pin['size'] and item['digest']=='sha256:'+pin['sha256']
            and evidence['workflow_run']==origin and evidence['expired'] is False
            and evidence['name']==f"jg2-alpha-evidence-{run['id']}-1"
            and (evidence['id'],evidence['size_in_bytes'],evidence['digest'])==(
                expected['id'],expected['size'],'sha256:'+expected['sha256'])
            and comparison['status']=='ahead','unverified Alpha cache producer')
    compile_step = 'Compile link and inspect the complete iPhone application'
    names = ['Verify the public base, tools and dependencies',
             'Verify the Foundation patch and all production prerequisites',
             'Restore complete device history and verified Postbox increment',compile_step,
             'Seal isolated recovery checkpoint','Preserve isolated recovery checkpoint',
             'Retain the original application build evidence']
    steps = [s for s in job['steps'] if s['name'] in names]
    require([s['name'] for s in steps]==names and all(s['status']=='completed' and
            s['conclusion']==('failure' if s['name']==compile_step else 'success') for s in steps)
            and [s['name'] for s in job['steps'] if s['conclusion'] not in ('success','skipped')]==[compile_step],
            'missing Alpha checkpoint')


def main():
    env = os.environ
    require(__debug__ and env.get('JG2_CACHE_SET')=='full' and env.get('JG2_CACHE_RUN')=='49396373939'
            and not env.get('JG2_RECOVER') and env['GITHUB_REPOSITORY']==cache.REPO
            and env['GITHUB_REF']=='refs/heads/'+cache.BRANCH and baseline.sha256(SOURCE)=='ce5fa029c08ab4199c43f49899746170c517df3c7503c14edef0d89022a1f4e0',
            'unreviewed Alpha restore')
    start = time.monotonic()
    evidence = Path(env['CAMPAIGN_EVIDENCE'])
    work = Path(env['CAMPAIGN_SCRATCH'])
    pin = cache.proof.artifacts.load(SOURCE)
    meta = pin['meta']
    require(meta['environment']==baseline.sha256(evidence/'b0.json') and
            meta['inputs']==baseline.sha256(HERE/'source.json') and
            meta['toolchain_namespace']==env['TOOLCHAIN_NAMESPACE'],'incompatible Alpha environment')
    api = 'repos/'+cache.REPO+'/'
    actions = api+'actions/'
    authorize(pin,baseline.gh_json(actions+f"runs/{meta['source_run']}/attempts/1"),
              baseline.gh_json(actions+f"jobs/{pin['job']}"),baseline.gh_json(actions+f"artifacts/{pin['id']}"),
              baseline.gh_json(api+'compare/'+meta['source_sha']+'...'+env['GITHUB_SHA']+'?per_page=1'),
              baseline.gh_json(actions+f"artifacts/{pin['evidence']['id']}"))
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
