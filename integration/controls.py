"""Reuse only the independent host and asset steps from their reviewed producer."""
from pathlib import Path
import hashlib
import os
import subprocess
import tempfile
import zipfile

if __package__:
    from . import continuity as cache
else:
    import continuity as cache

require, load = cache.proof.require, cache.proof.artifacts.load
HERE = cache.HERE
RUN, JOB, ARTIFACT = 49370528725, 151941797023, 16805607339
SHA = '52721d441c669b7d46092e51755c3cbb4f282d8a'
DIGEST = '2ef6a2c08f60a08260911825d1342060132026b3174012f278d55f1a0ff50f22'
SIZE = 14305231
INPUT = '8547e30e385dd3a5f8faade949e9749067a2182b3277f195e47fc6bd2dd9c267'
TOOLS = {'fr09checks':'c63ec30502c0b71a850ca2dcc7607a8c35e73133',
         'integration/host.sh':'a681cd362baf7a34d7e1aa3ecc18a06f12c2aa77',
         'integration/assets.py':'368afddc4471a525901c0acb2a89413aef32e584',
         'campaign02/prepare.py':'9a564a5770154cb36c0b1f92cb96b098564bf270'}
STEPS = ['Run accumulated functional controls','Verify resource membership and Apple asset compilation',
         'Retain evidence even on a failed check']
FILES = ['host.log','resource-graph.xml','resource-owners.json','icons.plist','artwork.json']


def verify(job, artifact, archive, evidence, tools):
    producer = artifact['workflow_run']
    require(job['id']==JOB and job['run_id']==producer['id']==RUN and job['name']=='controls'
            and job['status']=='completed' and job['run_attempt']==1
            and job['head_sha']==producer['head_sha']==SHA
            and job['head_branch']==producer['head_branch']==cache.BRANCH
            and producer['repository_id']==producer['head_repository_id']==1237883391
            and artifact['id']==ARTIFACT and artifact['name']==f'jg2-modules-{RUN}-1'
            and artifact['expired'] is False and artifact['size_in_bytes']==archive.stat().st_size==SIZE
            and artifact['digest']=='sha256:'+DIGEST and cache.baseline.sha256(archive)==DIGEST,'control producer')
    steps = [s for s in job['steps'] if s['name'] in STEPS]
    require([s['name'] for s in steps]==STEPS and all(s['status']=='completed' and s['conclusion']=='success'
            for s in steps), 'missing independent success')
    require(tools==TOOLS,'changed controls')
    with zipfile.ZipFile(archive) as z:
        names = FILES+['verified.json','b0.json']
        require(all(z.namelist().count(n)==1 and 0<z.getinfo(n).file_size<2**21 for n in names),'bad controls')
        prior = cache.proof.artifacts.decode(z.read('verified.json').decode())
        current = load(evidence/'verified.json')
        require(z.read('b0.json')==(evidence/'b0.json').read_bytes() and
                hashlib.sha256(z.read('verified.json')).hexdigest()==INPUT
                and current==load(HERE/'source.json') and prior['base']==current['base']
                and prior['files'].keys()==current['files'].keys()
                and all(v==prior['files'][p] or p.endswith('.swift') for p,v in current['files'].items()),
                'changed environment, graph or resources')
        # All Swift used by host.sh is covered independently by fr09checks.
        return {name:z.read(name) for name in FILES}


def main():
    evidence = Path(os.environ['CAMPAIGN_EVIDENCE'])
    try:
        # Without a verified restore from this exact producer, run the steps locally.
        receipt = load(evidence/'restored-production.json')
        require(receipt['source']==str(RUN) and receipt['artifact']==16807215741, 'new producer')
        tools = {n:subprocess.check_output(['git','rev-parse','HEAD:'+n],text=True).strip() for n in TOOLS}
        api = f'repos/{cache.REPO}/actions/'
        job = cache.baseline.gh_json(api+f'jobs/{JOB}')
        artifact = cache.baseline.gh_json(api+f'artifacts/{ARTIFACT}')
        with tempfile.TemporaryDirectory() as work:
            archive = Path(work)/'records.zip'
            cache.download_pinned(archive,'controls',ARTIFACT,SIZE)
            files = verify(job,artifact,archive,evidence,tools)
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError,zipfile.BadZipFile) as error:
        print('Independent inputs require fresh checks',type(error).__name__)
        return
    for name,data in files.items():
        with (evidence/name).open('xb') as f:
            f.write(data)
    cache.save(evidence/'independent.json',dict(run=RUN,job=JOB,artifact=ARTIFACT,digest=DIGEST,steps=STEPS,tools=tools))
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:
        print('verified=yes',file=out)


if __name__=='__main__':
    main()
