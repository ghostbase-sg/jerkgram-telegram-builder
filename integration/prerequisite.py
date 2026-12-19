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
pin = {'run': 50511152777, 'job': 155855536503, 'sha': '26845a0da98cd91a0c894509ed999208094495f5', 'evidence': (17319723023, 38417914, '16bc63a2cf876303d2619595441d54448a370e9bd6fbb413f7a2350ed68a7730')}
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
        import controls
        previous = read('verified.json')
        require(proof.artifacts.equal(read('independent.json'),dict(run=controls.RUN,job=controls.JOB,
                artifact=controls.ARTIFACT,digest=controls.DIGEST,steps=controls.STEPS,tools=controls.TOOLS)),
                'wrong independent controls')
        same_production(previous,current)
        require(current==previous, 'different native source receipt')
        require(current==proof.artifacts.load(cache.HERE/'source.json')
                and z.read('b0.json')==(evidence/'b0.json').read_bytes(), 'different build environment')
        inputs = proof.expected(current)
        process, result = read('production-process.json'), read('modules.json')
        require(process['exit']==process['graph_exit']==result['exit']==0 and len(inputs)==117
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
    selected = [s for s in job['steps'] if s['name'] in steps]
    require(job['id']==pin['job'] and job['name']=='controls' and job['run_id']==pin['run']
            and job['run_attempt']==1 and job['head_sha']==pin['sha'] and job['head_branch']=='infra/jg2-foundation-native'
            and job['status']=='completed' and job['conclusion']=='success'
            and [s['name'] for s in selected]==steps
            and all(s['status']=='completed' and s['conclusion']=='success' for s in selected),
            'production not confirmed')


import native_carry
import native_extra
host = {'run': 50511152777, 'job': 155862035727, 'sha': '26845a0da98cd91a0c894509ed999208094495f5', 'evidence': (17320112617, 960157, '05b95f43b28a256c7f1e091c1c1f234706c10ba1c2822e863684bb999482ff31')}


def recheck(evidence):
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
    native_carry.fetch_hosts(cache,native_extra,host,'infra/jg2-foundation-native',evidence)
    ident,size,_ = pin['evidence']
    item = cache.baseline.gh_json(f"repos/{cache.REPO}/actions/artifacts/{ident}")
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work)/'production.zip'
        cache.download_pinned(archive,'production',ident,size)
        cache.save(evidence/'prerequisite.json',verify(item,archive,evidence))


if __name__=='__main__':
    main()
