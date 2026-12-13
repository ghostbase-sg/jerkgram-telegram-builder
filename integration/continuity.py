"""Serialized development cache. Reuse the pinned bounded release codec, never a release writer."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import tempfile
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / 'tools/jg-build'
sys.path.insert(0, str(TOOLS))
import baseline

REPO = 'ghostbase-sg/jerkgram-telegram-builder'
BRANCH = 'infra/jg2-campaign02-apple'
WORKFLOW = '.github/workflows/jg2-modules.yml'
INSTALLER = TOOLS / 'cache_snapshot.py'
PIN = '1bf94b003f9e4ec959f4b7300a385e85b8978f26f6a174a7c83cb9516220639d'
PARTS = 3  # Historical input generations only
OUTPUT_PARTS = 12

def save(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')

def inventory(root):
    entries = {}
    for kind in ('ac', 'cas'):
        folder = root / kind
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError(kind)
        for file in folder.rglob('*'):
            if file.is_symlink() or not (file.is_file() or file.is_dir()):
                raise ValueError(file)
            if file.is_file():
                entries[str(file.relative_to(root))] = file.stat().st_size
    return entries

def split(root, work, entries, count=PARTS):
    # Self-contained generation. Hard links exist only in this run's private scratch.
    sizes = [0] * count
    for kind in ('ac', 'cas'):
        files = sorted((p for p in entries if p.startswith(kind+'/')), key=lambda p: (-entries[p], p))
        if len(files) < count:
            raise ValueError('incomplete cache')
        for n, file in enumerate(files):
            i = n if n < count else sizes.index(min(sizes))
            path = work / str(i) / file
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(root / file, path)
            sizes[i] += entries[file]
    return sizes

def merge(part, root):
    for file in inventory(part):
        path = root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        os.link(part / file, path)  # Reject duplicates, never overwrite.
        (part / file).unlink()

def find_generation(prefix, sha):
    query = urlencode(dict(branch=BRANCH, event='push', status='success', per_page=100))
    page = 1
    api = 'repos/'+REPO+'/actions/'
    while True:
        runs = baseline.gh_json(api+'workflows/jg2-modules.yml/runs?'+query+'&page='+str(page))['workflow_runs']
        for run in runs:
            if run['path'].split('@')[0] != WORKFLOW or run['head_branch'] != BRANCH:
                continue
            if '[jg2-modules]' not in run['head_commit']['message']:
                continue
            items = baseline.gh_json(api+'runs/'+str(run['id'])+'/artifacts?per_page=100')['artifacts']
            key = prefix + str(run['id'])+'-'+str(run['run_attempt'])+'-'
            parts = {a['name']:a for a in items if a['name'].startswith(key) and not a['expired']}
            if not parts:
                continue
            if set(parts) != {key+str(i) for i in range(PARTS)}:
                raise ValueError('incomplete generation')
            comparison = baseline.gh_json('repos/'+REPO+'/compare/'+run['head_sha']+'...'+sha+'?per_page=1')
            if comparison['status'] not in ('ahead', 'identical'):
                raise ValueError('unrelated producer')
            return run, [parts[key+str(i)] for i in range(PARTS)]
        if len(runs) < 100:
            return None
        page += 1

# Production and its three uploads completed before the simulator ran out
# of space. This exception is pinned to one producer, attempt and exact bytes.
# The shared release installer and general success-only selector are unchanged.
PRODUCTION_RUN = 49036487325
PRODUCTION_INVENTORY = {
    "cas": {
        "files": 69284,
        "bytes": 22879425007,
        "sha256": "ef59e5ce05d05636c3b784c3cf395023fdaff8e95a16c50bdee48f66462b3006"
    },
    "ac": {
        "files": 32314,
        "bytes": 35525174,
        "sha256": "5cefb4390dcfd0128d78ea7db03badeac3372d7610ce8311de20431cacd06ee7"
    },
    "references": 174697,
    "trees": 18
}
PRODUCTION_JOB = 150832462594
PRODUCTION_SHA = 'b93e3a94f98bff3ad95e1c65f487d3540c399c71'
PRODUCTION_ROUTE = 'e8d74f76e2f36660cf5f333e9755bb6c50300729ec42ba9533beb1c68b7c882c'
PRODUCTION_KEY = '70601f263f5c1c0a774619a420b6dafc594d2a271f78e3295151c66dae3f3ddf'
PRODUCTION_PARTS = (
    (16645548574, 3071757243, "f0020af432d8e021d41c8c8617a7b351d9315c9c7a016619315581b62a148259"),
    (16646326143, 3010575315, "1cdcf82a1310e957c02589bed9c6ec6a235d368a7b20b2aeff536e64c4b73845"),
    (16646326235, 3211344514, "72ded35f0487c1a7e876e9c0290c11a71f685facbb7699a17a0a2c408810faf5"),
)
PRODUCTION_STEPS = (
    "Set up job",
    "Run actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
    "Set runner-local paths and check the log decoder",
    "B0 — public Official pin, toolchain and dependencies",
    "Restore verified development generation or bootstrap once",
    "Verify development sources and compile selected libraries",
    "Seal cumulative development AC and CAS",
    "Save development part 0", "Save development part 1", "Save development part 2",
    "Verify the twenty production module actions",
    "Run accumulated functional controls",
)



# FR12 completed all requested Swift actions and uploaded the sealed cache
# before the separate ZIP coverage assertion. This is a cache-only exception.
SWIFT_RUN = 49123176059
SWIFT_SHA = '98b3f6557bba62d878cb528713e14125f9f62f70'
SWIFT_ROUTE = '7a79420a2d2fe08cc964b9c663a73b8bab5e9f090c849510b6d8662157a5f224'
SWIFT_KEY = '5c0f7badcb1382aa2c81324dd51a42bb0cc0007e965dc06d4bed0e9f99063393'
SWIFT_PARTS = ((16681464274, 3125112106, '05fe0019d77fd6cf1ecb603f9037a4ffded23ed92b4b76d7003a1f9ca552ed3f'), (16682356080, 3105156840, '0e05c64767974c3723174e7deb3281e01de1c458576f9c3a36b2be5458b5e934'), (16682550404, 3141803076, '7c3f21d3887cbf84e0834dc02cd885e779e437ffeef5ecd86744ec6fb0b893c6'))
SWIFT_INVENTORY = {'cas': {'files': 70125, 'bytes': 23173888848, 'sha256': 'e1d9bf302b4bf58f54c47a12af46a432355fb73f510cc26a8486bbb200b013be'}, 'ac': {'files': 32939, 'bytes': 36785831, 'sha256': 'cf439ea79d83cc153385d69a7d3692d27b7fd18ba3f428439421e6b4223ab05c'}, 'references': 180777, 'trees': 18}
SWIFT_STEPS = PRODUCTION_STEPS[:4] + (
    'Restore pinned production cache after verifying every part',
    *PRODUCTION_STEPS[5:10],
    'Verify production module and native ZIP actions',
)


def swift_parts(config, run, job, artifacts, relation):
    key = hashlib.sha256(json.dumps(dict(config, route=SWIFT_ROUTE), sort_keys=True).encode()).hexdigest()
    if key != SWIFT_KEY or relation not in ('ahead','identical'):
        raise ValueError('incompatible compiler, dependencies or ancestry')
    if not (run['id'] == SWIFT_RUN and run['run_attempt'] == 1 and run['workflow_id'] == 451043135
            and run['status'] == 'completed' and run['conclusion'] == 'failure' and run['event'] == 'push'
            and run['repository']['full_name'] == run['head_repository']['full_name'] == REPO
            and run['head_sha'] == SWIFT_SHA and run['head_branch'] == BRANCH
            and run['path'] == WORKFLOW and '[jg2-modules]' in run['head_commit']['message']):
        raise ValueError('wrong Swift invocation')
    if not (job['id'] == 151108890551 and job['name'] == 'controls' and job['run_id'] == SWIFT_RUN
            and job['run_attempt'] == 1 and job['head_sha'] == SWIFT_SHA and job['head_branch'] == BRANCH
            and job['status'] == 'completed' and job['conclusion'] == 'failure'):
        raise ValueError('wrong Swift producer')
    steps = job['steps'][:11]
    if tuple(step['name'] for step in steps) != SWIFT_STEPS:
        raise ValueError('unexpected producer steps')
    for number, step in enumerate(steps, 1):
        if not (step['number'] == number and step['status'] == 'completed'
                and step['conclusion'] == ('failure' if number == 11 else 'success')
                and step['started_at'] and step['completed_at'] and step['started_at'] <= step['completed_at']
                and (number == 1 or step['started_at'] >= steps[number-2]['completed_at'])):
            raise ValueError('Swift build, seal and three uploads must precede the known audit failure')
    if len(artifacts) != PARTS:
        raise ValueError('incomplete Swift generation')
    parts = sorted(artifacts, key=lambda a: a['name'])
    for i, (artifact, (ident, size, digest)) in enumerate(zip(parts, SWIFT_PARTS)):
        source = artifact['workflow_run']
        if not (artifact['id'] == ident and artifact['size_in_bytes'] == size and artifact['expired'] is False
                and artifact['digest'] == 'sha256:'+digest
                and artifact['name'] == f'jg2-dev-v1-{key}-{SWIFT_RUN}-1-{i}'
                and source['id'] == SWIFT_RUN and source['head_sha'] == SWIFT_SHA
                and source['repository_id'] == source['head_repository_id'] == 1237883391
                and source['head_branch'] == BRANCH):
            raise ValueError('untrusted Swift cache part')
    return parts


def swift_generation(config, sha):
    api = 'repos/'+REPO+'/'
    attempt = api+f'actions/runs/{SWIFT_RUN}/attempts/1'
    run = baseline.gh_json(attempt)
    jobs = baseline.gh_json(attempt+'/jobs?per_page=100')
    artifacts = baseline.gh_json(api+f'actions/runs/{SWIFT_RUN}/artifacts?per_page=100')
    relation = baseline.gh_json(api+'compare/'+SWIFT_SHA+'...'+sha+'?per_page=1')
    if jobs['total_count'] != 2 or artifacts['total_count'] != len(artifacts['artifacts']):
        raise ValueError('unexpected producer inventory')
    job, = [j for j in jobs['jobs'] if j['name'] == 'controls']
    caches = [a for a in artifacts['artifacts'] if a['name'].startswith('jg2-dev-') or a['name'].startswith('jg2-partial-')]
    return run, swift_parts(config, run, job, caches, relation['status'])


def production_parts(config, run, jobs, artifacts, relation):
    key = hashlib.sha256(json.dumps(dict(config, route=PRODUCTION_ROUTE), sort_keys=True).encode()).hexdigest()
    if key != PRODUCTION_KEY or relation not in ('identical', 'ahead'):
        raise ValueError('incompatible Apple configuration or producer ancestry')
    if not (run['id'] == PRODUCTION_RUN and run['run_attempt'] == 1 and run['workflow_id'] == 451043135
            and run['status'] == 'completed' and run['conclusion'] == 'failure' and run['event'] == 'push'
            and run['repository']['full_name'] == run['head_repository']['full_name'] == REPO
            and run['head_sha'] == PRODUCTION_SHA and run['head_branch'] == BRANCH
            and run['path'] == WORKFLOW and '[jg2-modules]' in run['head_commit']['message']):
        raise ValueError('wrong production invocation')
    if len(jobs) != 1:
        raise ValueError('unexpected job set')
    job = jobs[0]
    if not (job['id'] == PRODUCTION_JOB and job['name'] == 'controls' and job['run_id'] == PRODUCTION_RUN
            and job['run_attempt'] == 1 and job['head_sha'] == PRODUCTION_SHA and job['head_branch'] == BRANCH
            and job['status'] == 'completed' and job['conclusion'] == 'failure'):
        raise ValueError('wrong producer job')
    steps = job['steps']
    if (len(steps) < 13 or tuple(step['name'] for step in steps[:12]) != PRODUCTION_STEPS
            or any(step['number'] != n or step['status'] != 'completed' or step['conclusion'] != 'success'
                   or not step['completed_at'] for n, step in enumerate(steps[:12], 1))
            or steps[12]['number'] != 13 or steps[12]['name'] != 'Run accumulated simulator XCTest including diagnostics'
            or not steps[12]['started_at'] or steps[12]['started_at'] < steps[11]['completed_at']):
        raise ValueError('production, cache upload or owner audit not proven')
    if len(artifacts) != PARTS:
        raise ValueError('incomplete production cache')
    parts = sorted(artifacts, key=lambda a: a['name'])
    for i, (artifact, (ident, size, digest)) in enumerate(zip(parts, PRODUCTION_PARTS)):
        source = artifact['workflow_run']
        if not (artifact['id'] == ident and artifact['size_in_bytes'] == size and artifact['expired'] is False
                and artifact['digest'] == 'sha256:'+digest
                and artifact['name'] == f'jg2-dev-v1-{key}-{PRODUCTION_RUN}-1-{i}'
                and source['id'] == PRODUCTION_RUN and source['head_sha'] == PRODUCTION_SHA
                and source['repository_id'] == source['head_repository_id'] == 1237883391
                and source['head_branch'] == BRANCH):
            raise ValueError('untrusted production cache part')
    return parts


def production_generation(config, sha):
    api = 'repos/'+REPO+'/'
    attempt = api+f'actions/runs/{PRODUCTION_RUN}/attempts/1'
    run = baseline.gh_json(attempt)
    jobs = baseline.gh_json(attempt+'/jobs?per_page=100')
    artifacts = baseline.gh_json(api+f'actions/runs/{PRODUCTION_RUN}/artifacts?per_page=100')
    if jobs['total_count'] != 1 or artifacts['total_count'] != PARTS:
        raise ValueError('unexpected producer inventory')
    relation = baseline.gh_json(api+'compare/'+PRODUCTION_SHA+'...'+sha+'?per_page=1')
    return run, production_parts(config, run, jobs['jobs'], artifacts['artifacts'], relation['status'])


def install_production_part(archive, part, policy, index):
    swift = policy['source_run'] == str(SWIFT_RUN)
    ident, size, digest = (SWIFT_PARTS if swift else PRODUCTION_PARTS)[index]
    if policy['artifact_id'] != ident or policy['artifact_zip_sha256'] != digest or archive.stat().st_size != size:
        raise ValueError('archive differs from pinned part')
    with tempfile.TemporaryDirectory(dir=part.parent) as temp:
        bundle = Path(temp)
        baseline.unpack_verified(archive, bundle, digest)
        if baseline.read_json(bundle/'cache.json')['development'] != (SWIFT_KEY if swift else PRODUCTION_KEY):
            raise ValueError('wrong generation in sealed manifest')
        baseline.restore(bundle, part, policy, INSTALLER)
    entries = inventory(part)
    if not all(any(name.startswith(kind+'/') for name in entries) for kind in ('ac', 'cas')):
        raise ValueError('empty AC or CAS segment')
    return entries


def download_ranges(artifact, total):
    block = 96 * 1024 * 1024
    # Check the region which lost four consecutive connections first.
    # The result is always verified as a single ZIP before any extraction.
    suspect = 805306368 if artifact == 16682356080 and total == 3105156840 else None
    if suspect is not None:
        small = 4 * 1024 * 1024
        for offset in range(suspect, suspect + block, small):
            yield offset, offset + small
    for start in range(0, total, block):
        if start != suspect:
            yield start, min(start + block, total)


def fetch_production_part(part, policy, index):
    parts = SWIFT_PARTS if policy['source_run'] == str(SWIFT_RUN) else PRODUCTION_PARTS
    artifact, total, digest = parts[index]
    if (artifact, digest) != (policy['artifact_id'], policy['artifact_zip_sha256']):
        raise ValueError('unexpected artifact')
    with tempfile.TemporaryDirectory(dir=part.parent) as temp:
        archive = Path(temp)/'artifact.zip'
        # The runner's connection repeatedly dropped mid-archive. Keep only
        # complete ranges in private scratch. No installation or extraction
        # until the entire ZIP matches the independently pinned digest.
        with archive.open('xb') as stream:
            for start, end in download_ranges(artifact, total):
                for attempt in range(4):
                    stream.seek(start)
                    result = subprocess.run(['gh','api','-H',f'Range: bytes={start}-{end-1}',
                                             f'repos/{REPO}/actions/artifacts/{artifact}/zip'],
                                            stdout=stream, stderr=subprocess.PIPE)
                    if result.returncode == 0:
                        if stream.tell() != end:
                            raise ValueError('wrong range length')
                        break
                    transient = (b'connection reset by peer', b'unexpected EOF', b'i/o timeout')
                    if attempt == 3 or not any(msg in result.stderr for msg in transient):
                        result.check_returncode()
                    print('Interrupted transfer, restarting range', index, start, end, stream.tell(), flush=True)
                    time.sleep(3 * (attempt + 1))
        print('Checking full pinned ZIP', artifact, total, flush=True)
        return install_production_part(archive, part, policy, index)


# The original producer pinned the exact archive contents. Additionally audit
# Bazel's REv2 output references, including files nested inside Tree blobs.
def fields(blob):
    offset = 0

    def varint():
        nonlocal offset
        value = 0
        for shift in range(0, 70, 7):
            if offset >= len(blob):
                break
            byte = blob[offset]
            offset += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError('invalid protobuf integer')

    while offset < len(blob):
        tag = varint()
        kind = tag & 7
        if tag < 8 or kind not in (0, 1, 2, 5):
            raise ValueError('invalid protobuf field')
        if kind == 0:
            yield tag >> 3, varint()
        else:
            size = varint() if kind == 2 else (8 if kind == 1 else 4)
            end = offset + size
            if end > len(blob):
                raise ValueError('truncated protobuf')
            yield tag >> 3, blob[offset:end]
            offset = end


def materialize_empty_blob(root, entries):
    # The pinned producer omitted only SHA256(b'') (size 0). Never accept a
    # missing nonempty blob or replace an existing object. Normalize in the
    # isolated staging directory, then verify every byte and AC reference.
    if len(entries) != 101597 or sum(entries.values()) != 22914950181:
        raise ValueError('incomplete pinned archive set')
    empty = hashlib.sha256(b'').hexdigest()
    name = f'cas/{empty[:2]}/{empty}'
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb'):
        pass
    entries[name] = 0


def production_inventory(root, entries):
    result = {}
    refs = 0
    trees = set()

    def require(digest):
        nonlocal refs
        info = dict(fields(digest))
        name = info[1].decode('ascii')
        path = f'cas/{name[:2]}/{name}'
        if entries.get(path) != info.get(2, 0):
            raise ValueError('missing CAS object or wrong size: '+name)
        refs += 1
        return path

    for kind in ('cas', 'ac'):
        checksum = hashlib.sha256()
        count = size = 0
        for path in sorted(p for p in entries if p.startswith(kind+'/')):
            key = path.split('/')[-1]
            if len(key) != 64 or not set(key) <= set('0123456789abcdef') or path != f'{kind}/{key[:2]}/{key}':
                raise ValueError('unexpected cache path')
            file = root/path
            digest = baseline.sha256(file)
            if kind == 'cas':
                if key != digest:
                    raise ValueError('corrupt CAS object')
            else:
                for field, value in fields(file.read_bytes()):
                    if field in (6, 8):  # stdout / stderr digest
                        require(value)
                    elif field == 2:  # OutputFile
                        require(dict(fields(value))[2])
                    elif field == 3:  # OutputDirectory
                        tree = require(dict(fields(value))[3])
                        if tree not in trees:
                            trees.add(tree)
                            for number, directory in fields((root/tree).read_bytes()):
                                if number in (1, 2):  # root / embedded children
                                    for part, node in fields(directory):
                                        if part == 1:  # FileNode
                                            require(dict(fields(node))[2])
            checksum.update(f'{path} {entries[path]} {digest}\n'.encode('ascii'))
            count += 1
            size += entries[path]
        result[kind] = dict(files=count, bytes=size, sha256=checksum.hexdigest())
    result.update(references=refs, trees=len(trees))
    return result


def verify_production_inventory(root, entries):
    result = production_inventory(root, entries)
    if result != PRODUCTION_INVENTORY:
        raise ValueError('unexpected production inventory')
    return result


def validated_actions(result):
    native = '//third-party/ZipArchive:ZipArchive'
    requested = set(result['targets']) | {native}
    completed = {t for t, ok in result['completed'] if ok}
    assert completed and completed <= requested
    for target in completed:
        kinds = ('ObjcCompile', 'CppCompile') if target == native else ('SwiftCompile',)
        assert any(row['target'].lstrip('@') == target and row['mnemonic'] in kinds and row['digest']
                   for row in result['selected']), ('missing compile action', target)
    if result['exit'] == 0:
        assert requested == completed and all(ok for _, ok in result['completed'])
    return completed

def main(mode):
    env = os.environ
    if not __debug__ or env['GITHUB_REPOSITORY'] != REPO or env['GITHUB_REF'] != 'refs/heads/'+BRANCH:
        raise ValueError('unexpected runtime or builder')
    assert baseline.sha256(INSTALLER) == PIN
    assert baseline.sha256(TOOLS/'baseline.py') == '5e99257217014f7f9dae0d7f3a2561555378665a6aaf0753e2c12c19d77bb637'
    work = Path(env['CAMPAIGN_SCRATCH'])
    evidence = Path(env['CAMPAIGN_EVIDENCE'])
    root = work/'seed'
    b0 = baseline.read_json(evidence/'b0.json')['checks']
    config = dict(toolchain=b0['toolchain'], official=b0['official'], pins=b0['gitlinks'],
                  namespace=env['TOOLCHAIN_NAMESPACE'], parts=PARTS,
                  route=baseline.sha256(HERE/'modules.py'), prepare=baseline.sha256(HERE.parent/'campaign02/prepare.py'))
    if mode == 'seal':
        config['parts'] = OUTPUT_PARTS
    fingerprint = hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()
    prefix = 'jg2-dev-v1-'+fingerprint+'-'
    sha = env['GITHUB_SHA']
    run_id = env['GITHUB_RUN_ID']
    attempt = env['GITHUB_RUN_ATTEMPT']
    if mode == 'restore':
        start = time.monotonic()
        # Pinned previous generation used identical production flags, but a
        # shorter library allowlist. Verify both route hashes independently.
        assert config['route'] == "9755b589a29d2d9fe470d7e9b70c6d693d1968010c2e2cbd616576245e480d16"
        prior = dict(config, route="665428f0b63c91657c0fa1e6cb9e34a6c6d03d37abb11067fa218c4ea8e7fa86")
        prior_key = hashlib.sha256(json.dumps(prior,sort_keys=True).encode()).hexdigest()
        assert prior_key == "ef3505a7c693c81b1eac9e2d4885b2b2ffbd96b640424b6488a5943fcc055a3f"
        # Only an explicit selection uses the older, fully green reserve.
        # Corruption, missing parts or failed checks never trigger silent fallback.
        selected = env.get('JG2_CACHE_RUN', str(PRODUCTION_RUN))
        if selected == str(PRODUCTION_RUN):
            run, parts = production_generation(config, sha)
        elif selected == str(SWIFT_RUN):
            run, parts = swift_generation(config, sha)
        elif selected == '49006615467':
            previous = find_generation('jg2-dev-v1-'+prior_key+'-', sha)
            if not previous or previous[0]['id'] != 49006615467:
                raise ValueError('pinned reserve unavailable')
            run, parts = previous
        else:
            raise ValueError('unapproved cache generation')
        receipt = dict(config=config, fingerprint=fingerprint, source=run['id'], artifacts=[],
                       production='swift_only_zip_unverified' if run['id'] == SWIFT_RUN else 'success', workflow=run['conclusion'], cache='verifying',
                       simulator='no_confirmed_result' if run['id'] == PRODUCTION_RUN else 'separate')
        if root.exists() or root.is_symlink():
            raise ValueError('expected a fresh seed path')
        with tempfile.TemporaryDirectory(dir=work) as temporary:
            staged = Path(temporary)/'cache'
            indices = (1, 0, 2) if run['id'] == SWIFT_RUN else range(len(parts))
            for i in indices:
                artifact = parts[i]
                assert artifact['digest'].startswith('sha256:') and artifact['workflow_run']['head_sha'] == run['head_sha']
                policy = dict(repository=REPO, source_sha=run['head_sha'], checkout_sha=run['head_sha'],
                              source_run=str(run['id']), source_attempt=str(run['run_attempt']),
                              toolchain_namespace=env['TOOLCHAIN_NAMESPACE'], source_branch=BRANCH,
                              source_workflow=WORKFLOW, producer_job='controls', installer_sha256=PIN,
                              artifact_zip_sha256=artifact['digest'][7:], artifact_id=artifact['id'], artifact_name=artifact['name'])
                part = Path(temporary)/('restore-'+str(i))
                if run['id'] in (PRODUCTION_RUN, SWIFT_RUN):
                    fetch_production_part(part, policy, i)
                else:
                    baseline.restore_github(part, policy, INSTALLER)
                merge(part, staged)
                receipt['artifacts'].append(policy)
            receipt['artifacts'].sort(key=lambda item: item['artifact_name'])
            entries = inventory(staged)
            if run['id'] == PRODUCTION_RUN:
                receipt['archive_files'] = len(entries)
                materialize_empty_blob(staged, entries)
                receipt['materialized_empty_sha256'] = hashlib.sha256(b'').hexdigest()
                receipt['inventory'] = verify_production_inventory(staged, entries)
            elif run['id'] == SWIFT_RUN:
                receipt['inventory'] = production_inventory(staged, entries)
                if receipt['inventory'] != SWIFT_INVENTORY:
                    raise ValueError('Swift generation AC/CAS mismatch')
            staged.rename(root)
        receipt['cache'] = 'verified'
        save(work/'initial.json', entries)
        receipt.update(files=len(entries), bytes=sum(entries.values()), seconds=time.monotonic()-start)
        save(evidence/'restore.json', receipt)
        with open(env['GITHUB_OUTPUT'],'a') as out:
            print('generation='+prefix+run_id+'-'+attempt, file=out)
    elif mode == 'seal':
        start = time.monotonic()
        result = baseline.read_json(evidence/'modules.json')
        verified = baseline.read_json(evidence/'verified.json')
        assert verified == baseline.read_json(HERE/'source.json')
        assert result['targets'] and result['targets'] == verified['targets']
        completed = validated_actions(result)
        partial = result['exit'] != 0
        # Failed builds are never promoted to the automatically restorable prefix.
        with open(env['GITHUB_OUTPUT'], 'a') as out:
            kind = 'jg2-partial-v1-' if partial else 'jg2-dev-v1-'
            print('generation='+kind+fingerprint+'-'+run_id+'-'+attempt, file=out)
        initial = baseline.read_json(work/'initial.json')
        entries = inventory(root)
        if not initial.keys() <= entries.keys():
            raise ValueError('cache lost entries during build')
        if not partial:
            save(evidence/'sealed-inventory.json', production_inventory(root, entries))
        producer = dict(source_run=run_id, source_attempt=attempt, source_sha=sha, checkout_sha=sha,
                        toolchain_namespace=env['TOOLCHAIN_NAMESPACE'], development=fingerprint)
        save(work/'producer.json', producer)
        sizes = split(root, work/'parts', entries, OUTPUT_PARTS)
        archives = []
        for i in range(OUTPUT_PARTS):
            dest = work/('bundle-'+str(i))
            baseline.seal(work/'parts'/str(i),dest,work/'producer.json')
            archives.append((dest/'cache.tar.zst').stat().st_size)
        save(evidence/'seal.json',dict(partial=partial,successful_targets=sorted(completed),files=len(entries),new_files=len(entries)-len(initial),bytes=sizes,
                                      compressed=archives,seconds=time.monotonic()-start,producer=producer))
    elif mode == 'publication':
        seal = baseline.read_json(evidence/'seal.json')
        prefix = ('jg2-partial-v1-' if seal['partial'] else 'jg2-dev-v1-') + seal['producer']['development'] + '-' + run_id + '-' + attempt + '-'
        endpoint = 'repos/'+REPO+'/actions/runs/'+run_id+'/artifacts?per_page=100'
        for delay in (0, 5, 15):
            time.sleep(delay)
            items = baseline.gh_json(endpoint)['artifacts']
            parts = [item for item in items if item['name'].startswith(prefix)]
            if len(parts) == OUTPUT_PARTS:
                break
        assert len(parts) == OUTPUT_PARTS and len({a['id'] for a in parts}) == OUTPUT_PARTS
        verified = []
        for i, size in enumerate(seal['compressed']):
            item, = [a for a in parts if a['name'] == prefix + str(i)]
            assert not item['expired'] and item['workflow_run']['head_sha'] == sha
            assert item['workflow_run']['id'] == int(run_id)
            digest = env['DIGEST_'+str(i)]
            assert len(bytes.fromhex(digest)) == 32 and item['digest'] == 'sha256:' + digest
            assert size <= item['size_in_bytes'] <= size + 8 * 1024**2
            verified.append({k:item[k] for k in ('id','name','size_in_bytes','digest')})
        assert len(verified) == OUTPUT_PARTS
        save(evidence/'publication.json', verified)
    else:
        raise ValueError(mode)

if __name__ == '__main__':
    main(sys.argv[1])
