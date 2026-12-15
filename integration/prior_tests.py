"""Replay six complete results from the reviewed partial simulator job.

The failed UI process and the ambiguous hosted log never supply a single
method. The raw invocation, including the failing runner and its XML, is
checked without editing any event. Live tests always require process exit 0.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

if __package__:
    from . import continuity as cache
else:
    import continuity as cache

proof = cache.proof
require, load, checksum = proof.require, proof.artifacts.load, proof.artifacts.checksum
RUN, JOB, ARTIFACT = 49452008917, 152233205333, 16841174900
SHA = '54d34777d9a8dd6e84b283c1922e7f846bade23c'
DIGEST = '154f6888a4c24145ac4ddaf31c60c4061ff74bafb01eb4851b583e1b1a1c108a'
SIZE = 11946633
ROOT = Path('/Users/runner/work/_temp/jg2-campaign02-49452008917-1/output/execroot/_main/bazel-out/darwin_arm64-dbg')
RETRY = {'UI', 'HarnessAccountContextTests'}
LAYOUT = ('Postbox', 'TelegramCore', 'UI', 'Display', 'Widget', 'Speech', 'Harness')
FIXTURE = 'submodules/Media/ConvertOpusToAAC/Tests/ConversionOwnershipTests.swift'


def producer(job, item):
    origin = item['workflow_run']
    steps = ['B0 — public Official pin, toolchain and dependencies',
             'Verify the identical snapshot on a fresh runner without production cache',
             'Confirm production inputs before simulator work',
             'Run accumulated simulator XCTest including diagnostics',
             'Collect original compiler and test evidence', 'Retain simulator evidence independently']
    seen = [s for s in job['steps'] if s['name'] in steps]
    require(job['id']==JOB and job['name']=='simulator' and job['run_id']==origin['id']==RUN
            and job['run_attempt']==1 and job['status']=='completed' and job['conclusion']=='failure'
            and job['head_sha']==origin['head_sha']==SHA and job['head_branch']==origin['head_branch']==cache.BRANCH
            and origin['repository_id']==origin['head_repository_id']==1237883391
            and item['name']==f'jg2-simulator-{RUN}-1' and item['expired'] is False
            and item['id']==ARTIFACT and item['size_in_bytes']==SIZE and item['digest']=='sha256:'+DIGEST
            and [s['name'] for s in seen]==steps and all(s['status']=='completed' and
            s['conclusion']==('failure' if n==3 else 'success') for n,s in enumerate(seen)), 'wrong simulator producer')


def compatible(prior, current):
    require(prior['base']==current['base'] and prior['targets']==current['targets']
            and prior['files'].keys()==current['files'].keys()==proof.catalog().keys()
            and all(name==FIXTURE or value==prior['files'][name] for name,value in current['files'].items())
            and proof.catalog()[FIXTURE]==('test','UI'), 'unverified simulator change')


def unpack(archive, dest, required, source):
    require(archive.stat().st_size==SIZE and checksum(archive)==DIGEST,'wrong simulator archive')
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            name = entry.filename
            require(name==Path(name).name and proof.artifacts.relative(name), 'non-flat archive')
            with z.open(entry) as src, (dest/name).open('xb') as out:
                shutil.copyfileobj(src,out)
    root = dest/'official'
    for files in required.values():
        for name, digest in files.items():
            src = source/name
            require(checksum(src)==digest, ('changed test source',name))
            path = root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,path)
    meta = load(dest/'retained.json')
    count = size = 0
    with subprocess.Popen(['zstd','-qdc',str(dest/'compiler.tar.zst')],stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
            for member in tar:
                name = member.name
                count += 1
                size += member.size
                require(member.isfile() and proof.artifacts.relative(name) and name.startswith('bazel-out/')
                        and count<=meta['files'] and size<=meta['bytes'], 'untrusted compiler output')
                path = root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                with tar.extractfile(member) as src, path.open('xb') as out:
                    shutil.copyfileobj(src,out)
        while proc.stdout.read(65536):
            pass
        require(proc.wait()==0 and size==meta['bytes'] and count==meta['files'], 'incomplete compiler evidence')
    return root


def saved_file(item, folder, leaf, path):
    expected = ROOT/'testlogs'/folder.relative_to(ROOT/'bazel-testlogs')/leaf
    digest = checksum(path)
    require(item['uri']==expected.as_uri() and not {'contents','symlinkTargetPath'}.intersection(item)
            and item.get('name',leaf)==leaf and item.get('digest',digest)==digest
            and str(item.get('length',path.stat().st_size))==str(path.stat().st_size), 'wrong archived BEP output')
    return digest


def replay(dest, root, required, flags, targets, runtime):
    result = load(dest/'simulator.json')
    prior_device = load(dest/'device.json')
    require(result['exit']==3 and result['targets']==targets and result['runtime']==runtime
            and prior_device['booted'] is True and load(dest/'simulator-space.json')['graph_exit']==0
            and result['flags']==[*flags,'--disk_cache='+str(ROOT.parents[4]/'simulator-cache'),
                '--local_test_jobs=1','--nocache_test_results',
                '--test_arg=--destination=platform=ios_simulator,id='+prior_device['device']], 'simulator configuration')
    require(len(targets)==len(LAYOUT)==len(set(targets)), 'ambiguous test bundles')
    groups = dict(zip(LAYOUT,targets))
    methods = proof.methods()
    actions, runs, passed = [], {}, {}
    batches = [('simulator',dict(zip(targets[:4],LAYOUT[:4])),None)]
    for group in ('Widget','Speech','HarnessAccountContextTests','HarnessExternalSetUndoTests'):
        cls, = {v.split('.')[0] for v in methods[group]}
        batches.append((group,{groups['Harness' if group.startswith('Harness') else group]:group},cls))
    for name, batch, selected in batches:
        process = load(dest/(name+'-process.json'))
        run = process['invocation']
        failures = {groups['UI']:11} if name=='simulator' else {}
        require(process['targets']==list(batch) and process['filter']==selected
                and all(v['invocation']!=run for v in runs.values()), 'different invocation or filter')
        paths = {ROOT/'bazel-testlogs'/t[2:].replace(':','/'):g for t,g in batch.items()}

        def resolve(item, folder, leaf):
            return saved_file(item,folder,leaf,dest/(paths[folder]+'-'+leaf))

        receipt = proof.bazel.archived_tests(dest/(name+'.jsonl'),run,list(batch),process['exit'],ROOT,resolve,failures)
        rows = proof.read_actions(dest/(name+'.zst'),required,root,run,receipt['outputs'],archived_failures=failures)
        runs[name] = receipt
        actions.extend(rows)
        for target, group in batch.items():
            if group in RETRY:
                continue
            lib = proof.TEST_LIBS['Harness' if group.startswith('Harness') else group]
            passed[group] = proof.test_receipt(group,dest/(group+'-test.log'),dest/(group+'-test.xml'),methods[group],
                                 module=proof.test_module(actions,lib),wrapper=target[2:].replace(':','/'))
    require(passed.keys()==methods.keys()-RETRY and sum(map(len,passed.values()))==281, 'wrong independent coverage')
    return dict(runs=runs,methods=passed,actions=actions,inputs=proof.verify(actions,required,simulator=True))


def verify(evidence, source, current, flags, targets, runtime):
    required = proof.expected(current,simulator=True)
    del required[proof.TEST_LIBS['UI']]
    with tempfile.TemporaryDirectory() as work:
        dest = Path(work)
        root = unpack(evidence/'prior-simulator.zip',dest,required,source)
        prior = load(dest/'verified.json')
        compatible(prior,current)
        require((dest/'b0.json').read_bytes()==(evidence/'b0.json').read_bytes()
                and load(dest/'support-files.json')==proof.support(),'changed environment or support')
        result = replay(dest,root,required,flags,targets,runtime)
        return dict(run=RUN,job=JOB,artifact=ARTIFACT,sha256=DIGEST,producer=prior['head'],consumer=current['head'],**result)


def partitions(methods):
    # Keep one test binary and split only at XCTest class boundaries. Use
    # positive filters, with exact, independent XML and log checks per slice.
    parts = {}
    for case in sorted(methods['UI']):
        cls = case.split('.')[0]
        name = ('UIAudio' if cls=='ConversionOwnershipTests' else
                'UISettings' if cls.startswith('Jerkgram') else
                'UIFiles' if cls.startswith(('DocumentArchive','PersonalSettingsArchive','ThemeFileRead')) else 'UIViews')
        parts.setdefault(name,set()).add(case)
    require(set(parts)=={'UIAudio','UISettings','UIViews','UIFiles'}, 'wrong UI partition')
    return parts


def combine(methods, previous, fresh):
    parts = partitions(methods)
    hosted = 'HarnessAccountContextTests'
    require(previous.keys()==methods.keys()-RETRY and fresh.keys()==parts.keys()|{hosted}
            and all(fresh[g]==sorted(cases) for g,cases in parts.items()), 'wrong retry coverage')
    result = dict(previous, UI=sorted(n for g in parts for n in fresh[g]), HarnessAccountContextTests=fresh[hosted])
    require(result=={g:sorted(names) for g,names in methods.items()}, 'incomplete simulator registry')
    return result


def main():
    api = 'repos/'+cache.REPO+'/'
    evidence = Path(os.environ['CAMPAIGN_EVIDENCE'])
    require(cache.baseline.gh_json(api+'compare/'+SHA+'...'+os.environ['GITHUB_SHA']+'?per_page=1')['status']
            in ('identical','ahead'), 'unrelated simulator producer')
    producer(cache.baseline.gh_json(api+f'actions/jobs/{JOB}'), cache.baseline.gh_json(api+f'actions/artifacts/{ARTIFACT}'))
    archive = evidence/'prior-simulator.zip'
    cache.download_pinned(archive,'simulator-proof',ARTIFACT,SIZE)
    require(archive.stat().st_size==SIZE and checksum(archive)==DIGEST,'simulator archive mismatch')


if __name__=='__main__':
    main()
