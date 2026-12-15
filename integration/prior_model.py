"""Verify the independently successful host suite before a simulator-only retry."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile

if __package__:
    from . import continuity as cache, model
else:
    import continuity as cache
    import model

proof = cache.proof
require = proof.require
RUN, JOB, ARTIFACT = 49405480056, 152066376906, 16814734565
SHA = 'e23f2aa1d762a0a328ffe9dd53acc6b27529b72d'
DIGEST = 'ddd7ee179e7ae9ee89094fc5667df5f06e652152d0e134dc06d565b501d5c08d'
SIZE = 174421
INPUT = 'f6f965d6b175cf556bd3d0cdf60c4c719c4186864a8481d0d9634a090be180f4'
LOCK = '7462de1a0734338621de32f25182c8df40d1c9b8b64271f45cf5da6fe1a5311e'
STEPS = ['B0 — public Official pin, toolchain and dependencies',
         'Verify the identical snapshot on a fresh runner without production cache',
         'Run the exclusive macOS MessageTranscriberTests with model fixtures',
         'Keep model results before the long simulator build']


def producer(job, item):
    origin = item['workflow_run']
    steps = job['steps'][3:7]
    require(job['id']==JOB and job['name']=='simulator' and job['run_id']==origin['id']==RUN
            and job['run_attempt']==1 and job['status']=='completed'
            and job['head_sha']==origin['head_sha']==SHA and job['head_branch']==origin['head_branch']==cache.BRANCH
            and origin['repository_id']==origin['head_repository_id']==1237883391
            and item['name']==f'jg2-model-{RUN}-1' and item['expired'] is False
            and item['id']==ARTIFACT and item['size_in_bytes']==SIZE and item['digest']=='sha256:'+DIGEST
            and [s['name'] for s in steps]==STEPS and all(s['status']=='completed' and s['conclusion']=='success'
                and s['number']==n for n,s in enumerate(steps,4)), 'unverified macOS producer')


def compatible(previous, current, lock):
    # Only the Postbox correction and simulator test files can vary. The
    # macOS package depends on the dictation engine and tinyasr/tinylid.
    catalog = proof.catalog()
    require(previous['base']==current['base'] and previous['targets']==current['targets']
            and previous['files'].keys()==current['files'].keys()==catalog.keys()
            and all(value==previous['files'][path] or path=='submodules/Postbox/Sources/SqliteValueBox.swift'
                    or catalog[path][0]=='test' for path,value in current['files'].items()),
            'different macOS graph or source')
    prior = dict(lock,head=previous['head'],patch=previous['patch'])
    require(hashlib.sha256((json.dumps(prior,indent=2,sort_keys=True)+'\n').encode()).hexdigest()==LOCK,
            'changed ASR pin, model, fixture or helper')


def receipt(evidence, current):
    archive = evidence/'prior-model.zip'
    require(archive.stat().st_size==SIZE and cache.baseline.sha256(archive)==DIGEST,'model archive mismatch')
    lock = proof.resources.pinned(current)
    with tempfile.TemporaryDirectory() as work, zipfile.ZipFile(archive) as z:
        parent = Path(work)
        for name in ('b0.json','verified.json','model-actions.json','model-process.json','model.json',
                     'model-test.log','model-test.xml','model.zst','model.jsonl'):
            entry, = [e for e in z.infolist() if Path(e.filename).name==name]
            (parent/name).write_bytes(z.read(entry))
        require(proof.artifacts.checksum(parent/'verified.json')==INPUT and
                (parent/'b0.json').read_bytes()==(evidence/'b0.json').read_bytes(), 'model toolchain or input drift')
        prior = proof.artifacts.load(parent/'verified.json')
        compatible(prior,current,lock)
        result,_ = proof.model_receipt_fields(parent,prior['head'],lock,LOCK,proof.model_expected(current))
        proc = proof.artifacts.load(parent/'model-process.json')
        require(proc['exit']==0 and proc['targets']==[proof.MODEL_TARGET]
                and proc['invocation']==result['run']['invocation'], 'changed model run')
        return dict(run=RUN,job=JOB,artifact=ARTIFACT,sha256=DIGEST,producer=prior['head'],consumer=current['head'],
                    invocation=proc['invocation'],tested=result['tested'],reads=result['reads'])


def recheck(evidence, current, source):
    require(proof.artifacts.equal(proof.artifacts.load(evidence/'prior-model.json'),receipt(evidence,current))
            and model.fixtures(source)==proof.resources.pinned(current)['files'],'changed historical model evidence')


def main():
    evidence, source = Path(os.environ['CAMPAIGN_EVIDENCE']), Path(os.environ['CAMPAIGN_SCRATCH'])/'official'
    current = proof.artifacts.load(evidence/'verified.json')
    api = 'repos/'+cache.REPO+'/'
    require(cache.baseline.gh_json(api+'compare/'+SHA+'...'+os.environ['GITHUB_SHA']+'?per_page=1')['status']
            in ('identical','ahead'), 'unrelated model producer')
    producer(cache.baseline.gh_json(api+f'actions/jobs/{JOB}'), cache.baseline.gh_json(api+f'actions/artifacts/{ARTIFACT}'))
    cache.download_pinned(evidence/'prior-model.zip','model',ARTIFACT,SIZE)
    lock = proof.resources.pinned(current)
    require(model.fixtures(source)==lock['files'],'wrong ASR resources')
    proof.resources.overlay(source,lock)
    cache.save(evidence/'prior-model.json',receipt(evidence,current))


if __name__=='__main__':
    main()
