"""Winter v2. Upload the two frozen trees directly with upload-artifact.
No staging copy or local archive on the producer. v1 stays independently pinned.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
import zlib

from baseline import check_producer, gh_json, sha256, verified_artifact

FORMAT = 'jerkgram-winter-ac-cas-zip-v2'
# Logical payload guard for v2 only. The runner must separately prove it has
# space to restore the actual index and enough room left for compilation.
MAX_BYTES = 40 << 30
MAX_ZIP = 20 << 30
MAX_INDEX = 64 << 20
MAX_FILES = 250000
RESERVE = 2 << 30
INDEX = 'winter-cache.json'
REPO = 'ghostbase-sg/jerkgram-telegram-builder'
WORKFLOW = '.github/workflows/build-official.yml'
PROVENANCE = ('source_sha', 'checkout_sha', 'source_run', 'source_attempt', 'toolchain_namespace')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def space(root, need):
    free = shutil.disk_usage(root).free
    print(f'Cache volume: free={free} required={need} reserve={RESERVE}', flush=True)
    require(free >= need + RESERVE, 'Insufficient space for full cache and reserve')


def identity(row):
    check_producer(row)
    require(row['checkout_sha'] == row['source_sha'], 'Unexpected checkout')
    return {k: row[k] for k in PROVENANCE}


def valid_name(name):
    parts = name.split('/')
    require(len(name) <= 256 and len(parts) >= 2 and parts[0] in ('ac', 'cas')
            and all(re.fullmatch(r'[a-zA-Z0-9._-]+', p) and p not in ('.', '..') for p in parts),
            'Invalid AC/CAS path')


def transfer(source, output=None):
    digest = hashlib.sha256()
    size = crc = 0
    while block := source.read(1 << 20):
        size += len(block)
        digest.update(block)
        crc = zlib.crc32(block, crc)
        if output is not None:
            output.write(block)
    return [size, crc, digest.hexdigest()]


def prepare(root, producer):
    origin = identity(producer)
    space(root, MAX_INDEX)
    require(not root.is_symlink(), 'Linked cache root')
    records = {}
    folded = set()
    total = 0
    for kind in ('ac', 'cas'):
        start = len(records)
        folder = root / kind
        require(folder.is_dir() and not folder.is_symlink(), 'Missing or linked cache tree')
        # scandir propagates unreadable directory errors, unlike some glob implementations.
        pending = [folder]
        while pending:
            with os.scandir(pending.pop()) as items:
                for item in items:
                    path = Path(item.path)
                    name = path.relative_to(root).as_posix()
                    valid_name(name)
                    require(name.lower() not in folded, 'Case collision')
                    folded.add(name.lower())
                    attrs = path.lstat()
                    if stat.S_ISDIR(attrs.st_mode):
                        pending.append(path)
                        continue
                    require(stat.S_ISREG(attrs.st_mode), 'Unexpected cache file type')
                    total += attrs.st_size
                    require(total <= MAX_BYTES, f'AC/CAS bytes {total} > {MAX_BYTES} at file {len(records)+1}')
                    require(len(records) < MAX_FILES, f'AC/CAS files {len(records)+1} > {MAX_FILES}')
                    with path.open('rb') as f:
                        record = transfer(f)
                    require(record[0] == attrs.st_size and attrs.st_mtime_ns == path.stat().st_mtime_ns,
                            'Cache changed after shutdown')
                    records[name] = record + [attrs.st_mtime_ns]
        require(len(records) > start, 'Empty ' + kind)
    data = json.dumps(dict(origin, type=FORMAT, files=records), sort_keys=True,
                      separators=(',', ':')).encode()
    require(len(data) <= MAX_INDEX, f'AC/CAS index bytes {len(data)} > {MAX_INDEX}')
    with (root / INDEX).open('xb') as f:
        f.write(data)
    print(f'Full AC/CAS: {len(records)} files, {total} bytes, index {len(data)} bytes', flush=True)
    return hashlib.sha256(data).hexdigest()


def inspect(archive, policy):
    entries = archive.infolist()
    require(1 < len(entries) <= MAX_FILES + 1, 'Invalid entry count')
    members = {e.filename: e for e in entries}
    require(len(members) == len(entries) and INDEX in members, 'Duplicate or missing index')
    for item in entries:
        require(stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                and item.filename == item.orig_filename and not item.is_dir()
                and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                and not (item.flag_bits & 1), 'Invalid ZIP member')
    require(members.pop(INDEX).file_size <= MAX_INDEX, 'Oversized index')
    data = archive.read(INDEX)
    require(hashlib.sha256(data).hexdigest() == policy['index_sha256'], 'Inventory digest mismatch')
    doc = json.loads(data)
    require(doc['type'] == FORMAT and identity(doc) == identity(policy), 'Unexpected producer')
    records = doc['files']
    require(records.keys() == members.keys() and len(set(k.lower() for k in members)) == len(members),
            'Missing or extra cache file')
    total = 0
    for name, item in members.items():
        valid_name(name)
        size, crc, digest, mtime = records[name]
        require((item.file_size, item.CRC) == (size, crc) and re.fullmatch('[a-f0-9]{64}', digest)
                and type(mtime) is int, 'Inventory and ZIP disagree')
        total += item.file_size
    require(total <= MAX_BYTES, f'AC/CAS bytes {total} > {MAX_BYTES}')
    require({n.split('/')[0] for n in members} == {'ac', 'cas'}, 'Incomplete cache')
    return records, total


RECLAIM = 64 << 20


def restore(path, destination, policy, *, consume_download=False):
    """Only fetch's private scratch ZIP may release already verified tails."""
    require(not destination.exists() and not destination.is_symlink(), 'Destination exists')
    require(path.stat().st_size <= MAX_ZIP and sha256(path) == policy['artifact_zip_sha256'],
            'ZIP digest or size mismatch')
    with path.open('r+b' if consume_download else 'rb') as stream, zipfile.ZipFile(stream) as archive:
        records, total = inspect(archive, policy)
        names = list(records)
        required = total + 4096 * len(records)
        if consume_download:
            # The central directory and verified inventory are now in memory.
            # Read backwards. Only reclaim a suffix after its last member passes.
            names.sort(key=lambda name: archive.getinfo(name).header_offset, reverse=True)
            original_size = remaining = path.stat().st_size
            allocated = required = 0
            for name in names:
                allocated += records[name][0] + 4096
                required = max(required, allocated - (original_size - remaining))
                offset = archive.getinfo(name).header_offset
                if remaining - offset >= RECLAIM:
                    remaining = offset
            remaining = original_size
        space(destination.parent, required)
        with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
            stage = Path(tmp) / 'cache'
            for name in names:
                record = records[name]
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as src, target.open('xb') as dst:
                    require(transfer(src, dst) == record[:3], 'Incorrect cache payload')
                os.utime(target, ns=(record[3], record[3]))
                if consume_download:
                    offset = archive.getinfo(name).header_offset
                    if remaining - offset >= RECLAIM:
                        stream.truncate(offset)
                        remaining = offset
                        require(shutil.disk_usage(destination.parent).free >= RESERVE, 'Cache reserve exhausted')
            stage.rename(destination)


class RemoteZip(io.RawIOBase):
    """Check the central directory and inventory without downloading another entire archive."""
    def __init__(self, endpoint, size):
        self.endpoint, self.size, self.pos = endpoint, size, 0
        self.start, self.data = -1, b''

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = max(0, (0, self.pos, self.size)[whence] + offset)
        return self.pos

    def read(self, n=-1):
        end = self.size if n < 0 else min(self.pos + n, self.size)
        require(end - self.pos <= 2 * MAX_INDEX, 'Oversized ZIP metadata')
        result = bytearray()
        while self.pos < end:
            if not self.start <= self.pos < self.start + len(self.data):
                self.start = self.pos
                stop = min(self.size, self.pos + (8 << 20))
                with subprocess.Popen(['gh', 'api', self.endpoint, '-H', f'Range: bytes={self.pos}-{stop-1}'],
                                      stdout=subprocess.PIPE) as process:
                    self.data = process.stdout.read(stop - self.pos + 1)
                    if len(self.data) != stop - self.pos:
                        process.kill()
                        raise ValueError('Artifact range unavailable')
                    require(process.wait() == 0, 'Artifact download failed')
            chunk = self.data[self.pos-self.start:end-self.start]
            result.extend(chunk)
            self.pos += len(chunk)
        return bytes(result)


def fetch(policy, destination):
    require(policy['repository'] == REPO and policy['source_workflow'] == WORKFLOW
            and policy['producer_job'] == 'compile' and policy['source_branch'].startswith('codex/winter-')
            and policy['installer_sha256'] == sha256(Path(__file__)), 'Untrusted v2 policy')
    identity(policy)
    require(type(policy['artifact_id']) is int and policy['artifact_id'] > 0, 'Bad artifact ID')
    base = f'repos/{REPO}/actions'
    path = base + '/artifacts/' + str(policy['artifact_id'])
    attempt = base + '/runs/' + policy['source_run'] + '/attempts/' + policy['source_attempt']
    artifact = gh_json(path)
    run = gh_json(attempt)
    jobs = gh_json(attempt + '/jobs?per_page=100')
    verified_artifact(policy, REPO, artifact, run, jobs)
    require(run['event'] == 'workflow_dispatch' and artifact['workflow_run']['head_sha'] == policy['source_sha']
            and any(j['name'] == 'baseline-receipt' and j['conclusion'] == 'success' for j in jobs['jobs']),
            'Unverified producer')
    steps = {step['name'] for job in jobs['jobs'] if job['name'] == 'compile'
             and job['conclusion'] == 'success' for step in job['steps'] if step['conclusion'] == 'success'}
    require({'Run native preflight before restoring AC/CAS',
             'Verify native coverage and compile the app once',
             'Audit actual iOS15 widget class layout before packaging',
             'Upload baseline independently of GitHub Cache'} <= steps, 'Incomplete compile evidence')
    size = artifact['size_in_bytes']
    require(0 < size <= MAX_ZIP, 'Invalid ZIP size')
    space(destination.parent, size)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        path_zip = Path(folder) / 'seed.zip'
        with path_zip.open('xb') as f:
            subprocess.run(['gh', 'api', path + '/zip'], stdout=f, check=True)
        restore(path_zip, destination, policy, consume_download=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['prepare', 'receipt', 'fetch'])
    parser.add_argument('policy', type=Path)
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    policy = json.loads(args.policy.read_text())
    if args.mode == 'prepare':
        digest = prepare(args.path, policy)
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            print('index=' + digest, file=f)
    elif args.mode == 'receipt':
        env = os.environ
        size = policy['size_in_bytes']
        require(0 < size <= MAX_ZIP, f'Bad AC/CAS ZIP size {size}, maximum {MAX_ZIP}')
        require(re.fullmatch('[a-f0-9]{64}', env['INDEX']), 'Invalid receipt')
        seed = dict(source_run=env['GITHUB_RUN_ID'], source_attempt=env['GITHUB_RUN_ATTEMPT'],
                    source_sha=env['GITHUB_SHA'], checkout_sha=env['GITHUB_SHA'],
                    source_branch=env['GITHUB_REF_NAME'], repository=REPO, producer_job='compile',
                    source_workflow=WORKFLOW, toolchain_namespace=env['NAMESPACE'],
                    index_sha256=env['INDEX'], installer_sha256=sha256(Path(__file__)),
                    artifact_id=policy['id'], artifact_name=policy['name'],
                    artifact_zip_sha256=policy['digest'].removeprefix('sha256:'))
        endpoint = f"repos/{REPO}/actions/artifacts/{policy['id']}/zip"
        with zipfile.ZipFile(RemoteZip(endpoint, size)) as archive:
            records, total = inspect(archive, seed)
        print(f'Confirmed {len(records)} files and {total} uncompressed bytes')
        args.path.write_text(json.dumps(seed, indent=2) + '\n')
    else:
        fetch(policy, args.path)
