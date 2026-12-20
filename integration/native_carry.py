"""Verify independent macOS evidence before a simulator-only retry.

Loaded by integration/prerequisite.py. The enclosing simulator job may have
failed later. Only the two completed invocations and their original identifiers
can be carried. The original archive is retained for full compiler replay.
"""
from pathlib import Path
import re
import shutil
import tempfile
import zipfile


def release_checkout_metadata(env, source, pin):
    """Discard only prepare.py's disposable clone database after verification and cquery."""
    run, attempt = env['GITHUB_RUN_ID'], env['GITHUB_RUN_ATTEMPT']
    if (env['GITHUB_ACTIONS'] != 'true' or env['GITHUB_JOB'] != 'simulator'
            or not all(re.fullmatch(r'[1-9][0-9]*', value) for value in (run, attempt))
            or not re.fullmatch(r'[0-9a-f]{40}', pin)):
        raise ValueError('not an isolated simulator job')
    scratch = Path(env['RUNNER_TEMP']).resolve(strict=True) / f'jg2-campaign02-{run}-{attempt}'
    database = source / '.git'
    if (source != scratch / 'official' or database.resolve(strict=True) != database
            or Path(env['CAMPAIGN_SCRATCH']).resolve(strict=True) != scratch
            or Path(env['GITHUB_WORKSPACE']).resolve(strict=True).is_relative_to(source)
            or not (database / 'modules').is_dir() or (database / 'worktrees').exists()
            or (database / 'HEAD').read_text().strip() != pin):
        raise ValueError('unexpected simulator checkout')
    before = shutil.disk_usage(scratch).free
    shutil.rmtree(database)
    after = shutil.disk_usage(scratch).free
    print('Simulator scratch before and after releasing checkout metadata', before, after, flush=True)
    return dict(before=before, after=after)


def same_producer(controls, host, archive, expected):
    """Direct jobs share a push. A detached job must attest the very same controls invocation."""
    same_run = controls['run'] == host['run']
    if same_run != (controls['sha'] == host['sha']):
        raise ValueError('different host and production input')
    if same_run:
        return
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if (names.count('prerequisite.json') != 1 or z.read('prerequisite.json') != expected
                or 'carried-host.json' in names or 'carried-host.zip' in names):
            raise ValueError('different host production receipt or indirect macOS result')


def check_job(job, pin, branch):
    required = [
        'B0 — public Official pin, toolchain and dependencies',
        'Verify the identical snapshot on a fresh runner without production cache',
        'Confirm production inputs before simulator work',
        'Run the exclusive macOS MessageTranscriberTests with model fixtures',
        'Verify the independent Settings v2 macOS XCTest suite',
        'Keep model results before the long simulator build',
        'Collect original compiler and test evidence',
        'Retain simulator evidence independently',
    ]
    completed = [s for s in job['steps'] if s['name'] in required]
    if not (job['id']==pin['job'] and job['name']=='simulator' and job['head_branch']==branch
            and job['status']=='completed' and job['conclusion'] in ('failure','success')
            and job['run_id']==pin['run'] and job['head_sha']==pin['sha'] and job['run_attempt']==1
            and [s['name'] for s in completed]==required
            and all(s['status']=='completed' and s['conclusion']=='success' for s in completed)):
        raise ValueError('missing direct macOS job evidence')


def host_results(proof, extra, work, m):
    load, equal = proof.artifacts.load, proof.artifacts.equal
    target = proof.TEST_LIBS['SettingsModel']
    suite, wrapper = target.split(':')[1], target[2:].replace(':','/')
    module = wrapper.replace('/','_')
    methods = (proof.HERE/'settings-methods.txt').read_text().splitlines()
    tested = proof.receipts.apple(suite,work/'settings-model-test.log',work/'settings-model-test.xml',
        methods,module=module,wrapper=wrapper,swift_suite=(module,suite))
    saved = load(work/'settings-model-actions.json')
    result = load(work/'settings-model.json')
    model, _ = proof.check_model_receipt(work,m)
    proof.require(len(set(tested))==len(tested)==17 and tested==result['tested']
                  and len(set(model['tested']))==len(model['tested'])==24
                  and result['target']==target and result['head']==m['head'] and equal(result['exit'],0)
                  and proof.test_module(saved,target)==module
                  and equal(proof.verify(saved,extra.settings_owners(proof,m),model=True),result['audit'])
                  and all(a['invocation']==result['run']['invocation'] for a in saved),
                  'incomplete or inconsistent macOS receipts')
    summary = {}
    for name,value in [('model',model),('settings-model',result)]:
        key = value['target']
        invocation = value['run']['invocation']
        outputs = {leaf:proof.artifacts.checksum(work/(name+'-'+leaf)) for leaf in ('test.log','test.xml')}
        proof.require(invocation and equal(value['run'],dict(invocation=invocation,completed=[[key,True]],
                      outputs={key:outputs})) and equal(load(work/(name+'-process.json')),
                      dict(exit=0,invocation=invocation,targets=[key])), 'different test invocation')
        summary[name] = dict(tested=value['tested'],invocation=invocation)
    proof.require(summary['model']['invocation']!=summary['settings-model']['invocation'], 'mixed host tests')
    return summary


def archived_hosts(cache, extra, pin, evidence):
    proof = cache.proof
    archive = evidence/'carried-host.zip'
    ident,size,digest = pin['evidence']
    proof.require(archive.stat().st_size==size and cache.baseline.sha256(archive)==digest, 'changed host archive')
    m = proof.artifacts.load(cache.HERE/'source.json')
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as work:
        names = z.namelist()
        proof.require(len(names)==len(set(names)) and z.testzip() is None
                      and z.read('verified.json')==(cache.HERE/'source.json').read_bytes()
                      and all(z.read(n)==(evidence/n).read_bytes() for n in ('b0.json','verified.json'))
                      and 'compiler.tar.zst' in names, 'different host environment or source')
        for name in ('model','settings-model'):
            for end in ('.json','-test.xml','-test.log','-actions.json','-process.json'):
                (Path(work)/(name+end)).write_bytes(z.read(name+end))
        summary = host_results(proof,extra,Path(work),m)
    return dict(job=pin['job'],run=pin['run'],sha=pin['sha'],artifact=ident,sha256=digest,results=summary)


def fetch_hosts(cache, extra, pin, branch, evidence):
    api = 'repos/'+cache.REPO+'/actions/'
    ident,size,digest = pin['evidence']
    check_job(cache.baseline.gh_json(api+'jobs/'+str(pin['job'])),pin,branch)
    artifact = cache.baseline.gh_json(api+'artifacts/'+str(ident))
    src = artifact['workflow_run']
    cache.proof.require(artifact['name']==f"jg2-simulator-{pin['run']}-1" and artifact['id']==ident
        and src['head_sha']==pin['sha'] and src['id']==pin['run'] and src['head_branch']==branch
        and src['repository_id']==src['head_repository_id']==1237883391 and artifact['expired'] is False
        and artifact['size_in_bytes']==size and artifact['digest']=='sha256:'+digest,'wrong host proof')
    cache.download_pinned(evidence/'carried-host.zip','hosts',ident,size)
    cache.save(evidence/'carried-host.json',archived_hosts(cache,extra,pin,evidence))
