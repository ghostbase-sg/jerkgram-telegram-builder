"""Gate a detached simulator invocation on an immutable Apple production result."""
import os
from pathlib import Path
import tempfile
import zipfile

if __package__:
    from . import continuity as cache
else:
    import continuity as cache

proof, pin = cache.proof, cache.CURRENT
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
            and source['head_sha']==pin['sha'] and source['id']==pin['run'] and source['head_branch']==cache.BRANCH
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
        require(current==proof.artifacts.load(cache.HERE/'source.json')
                and z.read('b0.json')==(evidence/'b0.json').read_bytes(), 'different build environment')
        inputs = proof.expected(current)
        process, result = read('production-process.json'), read('modules.json')
        require(process['exit']==process['graph_exit']==result['exit']==0 and len(inputs)==50
                and len(process['targets'])==len(inputs) and set(process['targets'])==set(inputs)
                and result['targets']==current['targets']
                and process['invocation']==result['invocation']
                and len(result['completed'])==len(inputs) and {k for k,v in result['completed'] if v is True}==set(inputs)
                and proof.artifacts.equal(result['selected'],read('actions.json'))
                and proof.artifacts.equal(proof.verify(result['selected'],inputs),read('owners.json')),
                'incomplete pinned production result')
    return dict(run=pin['run'],job=pin['job'],artifact=ident,sha256=digest,invocation=process['invocation'],
                producer=previous['head'],consumer=current['head'],targets=len(inputs))


def main():
    # The pin identifies an actual successful owners step that replayed
    # compact logs against compiler artifacts. A JSON summary alone cannot
    # authorize a different producer or a new production revision.
    evidence = Path(os.environ['CAMPAIGN_EVIDENCE'])
    config = proof.artifacts.load(evidence/'b0.json')['checks']
    config = dict(toolchain=config['toolchain'],official=config['official'],pins=config['gitlinks'],
                  prepare=cache.baseline.sha256(cache.HERE.parent/'campaign02/prepare.py'),
                  namespace=os.environ['TOOLCHAIN_NAMESPACE'])
    cache.parent_generation(config,os.environ['GITHUB_SHA'],pin)
    ident,size,_ = pin['evidence']
    item = cache.baseline.gh_json(f"repos/{cache.REPO}/actions/artifacts/{ident}")
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work)/'production.zip'
        cache.download_pinned(archive,'production',ident,size)
        cache.save(evidence/'prerequisite.json',verify(item,archive,evidence))


if __name__=='__main__':
    main()
