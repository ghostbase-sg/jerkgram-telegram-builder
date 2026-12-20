"""Gate a detached simulator invocation on an immutable Apple production result."""
import os
from pathlib import Path
import tempfile
import zipfile

if __package__:
    from . import continuity as cache
else:
    import continuity as cache

proof = cache.proof
pin = {'run': 50629793104, 'job': 156225761647, 'sha': '877eb9036253b36c3e8ae1bdd2a0939a8425dcdc', 'evidence': (17367929295, 42137699, 'cd8d28dd86275200da3c806a17bd256cc97bb689e2068dfaf98ed75a6ec18c71')}
require = proof.require


def same_production(previous, current):
    catalog = proof.catalog()
    require(previous['base']==current['base'] and previous['targets']==current['targets']
            and previous['files'].keys()==current['files'].keys()==catalog.keys()
            and all(value==previous['files'][path] or catalog[path][0]=='test'
                    for path,value in current['files'].items()), 'production or graph changed, run controls first')


def verify(artifact, archive, evidence):
    ident,size,digest = pin['evidence']
    source = artifact['workflow_run']
    require(artifact['name']==f"jg2-modules-{pin['run']}-1" and artifact['id']==ident
            and source['head_sha']==pin['sha'] and source['id']==pin['run'] and source['head_branch']=='infra/jg2-foundation-native'
            and source['repository_id']==source['head_repository_id']==1237883391
            and artifact['expired'] is False and artifact['size_in_bytes']==size==archive.stat().st_size
            and artifact['digest']=='sha256:'+digest and cache.baseline.sha256(archive)==digest, 'wrong production proof')
    with zipfile.ZipFile(archive) as z:
        def read(name):
            require(z.namelist().count(name)==1,'ambiguous production receipt')
            return proof.artifacts.decode(z.read(name).decode())
        current = proof.artifacts.load(evidence/'verified.json')
        previous = read('verified.json')
        same_production(previous,current)
        require(current==previous, 'different native source receipt')
        require(current==proof.artifacts.load(cache.HERE/'source.json')
                and z.read('b0.json')==(evidence/'b0.json').read_bytes(), 'different build environment')
        inputs = proof.expected(current)
        process, result = read('production-process.json'), read('modules.json')
        require(process['exit']==process['graph_exit']==result['exit']==0 and len(inputs)==126
                and len(process['targets'])==len(inputs) and set(process['targets'])==set(inputs)
                and result['targets']==current['targets']
                and process['invocation']==result['invocation']
                and len(result['completed'])==len(inputs) and {k for k,v in result['completed'] if v is True}==set(inputs)
                and proof.artifacts.equal(result['selected'],read('actions.json'))
                and proof.artifacts.equal(proof.verify(result['selected'],inputs),read('owners.json')),
                'incomplete pinned production result')
    return dict(run=pin['run'],job=pin['job'],artifact=ident,sha256=digest,invocation=process['invocation'],
                producer=previous['head'],consumer=current['head'],targets=len(inputs))


def producer(job):
    steps = ['B0 — public Official pin, toolchain and dependencies',
             'Restore pinned production cache after verifying every part',
             'Verify development sources and compile selected libraries',
             'Verify production module and native ZIP actions',
             'Validate unchanged independent controls against the original producer',
             'Collect original compiler and test evidence','Retain evidence even on a failed check']
    steps[-2:-2] = ['Run accumulated functional controls',
                    'Verify resource membership and Apple asset compilation']
    selected = [s for s in job['steps'] if s['name'] in steps]
    require(job['id']==pin['job'] and job['name']=='controls' and job['run_id']==pin['run']
            and job['run_attempt']==1 and job['head_sha']==pin['sha'] and job['head_branch']=='infra/jg2-foundation-native'
            and job['status']=='completed' and job['conclusion']=='success'
            and [s['name'] for s in selected]==steps
            and all(s['status']=='completed' and s['conclusion']=='success' for s in selected),
            'production not confirmed')


import native_carry
import native_extra
host = {'run': 50629793104, 'job': 156235116729, 'sha': '877eb9036253b36c3e8ae1bdd2a0939a8425dcdc', 'evidence': (17369282845, 973745, '92359ea2d2c9ea69862cedc8775a084b7468a5e96300053dec3d0b31bc6f7b74')}


def recheck(evidence):
    native_carry.same_producer(pin,host,evidence/'carried-host.zip',(evidence/'prerequisite.json').read_bytes())
    require(proof.artifacts.equal(proof.artifacts.load(evidence/'carried-host.json'),
            native_carry.archived_hosts(cache,native_extra,host,evidence)), 'different host evidence')


def main():
    # The producer's owners step replayed compact logs against compiler
    # artifacts. Its attestation remains independent of cache retention.
    evidence = Path(os.environ['CAMPAIGN_EVIDENCE'])
    api = 'repos/'+cache.REPO+'/'
    require(cache.baseline.gh_json(api+'compare/'+pin['sha']+'...'+os.environ['GITHUB_SHA']+'?per_page=1')
            ['status'] in ('ahead','identical'),'different producer ancestry')
    producer(cache.baseline.gh_json(api+f"actions/jobs/{pin['job']}"))
    ident,size,_ = pin['evidence']
    item = cache.baseline.gh_json(f"repos/{cache.REPO}/actions/artifacts/{ident}")
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work)/'production.zip'
        cache.download_pinned(archive,'production',ident,size)
        cache.save(evidence/'prerequisite.json',verify(item,archive,evidence))
    require(proof.artifacts.load(Path(os.environ['GITHUB_EVENT_PATH']))['before']==host['sha'],
            'different macOS parent')
    native_carry.fetch_hosts(cache,native_extra,host,'infra/jg2-foundation-native',evidence)
    recheck(evidence)


if __name__=='__main__':
    main()
