"""Join Bazel 9.2 build events and the files of an unsharded local run."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from uuid import uuid4

if __package__:
    from .artifacts import checksum, decode, require
else:
    from artifacts import checksum, decode, require


def invocation():
    return str(uuid4())


def flags(run, path):
    return ['--invocation_id=' + run, '--build_event_json_file=' + str(path)]


def compiler_outputs(required):
    """Request intermediate objects even on disk hits with top-level downloads.

    The selector only materializes candidates. The compact log, owner, driver
    bindings and actual file digests still have to agree for each one.
    """
    stems = {Path(path).stem for files in required.values() for path in files if path.endswith(('.m','.c','.swift'))}
    stems.update(label.split(':')[-1] for label in required)
    require(stems and all(s and '/' not in s for s in stems), 'empty compiler selection')
    return '--remote_download_regex=(.*/)?(' + '|'.join(map(re.escape,sorted(stems))) + ')([.]swift)?[.](o|d)$'


def file_result(item, root, leaf):
    uri = urlsplit(item['uri'])
    path = root/leaf
    require(uri.scheme == 'file' and not (uri.netloc or uri.query or uri.fragment)
            and not {'contents','symlinkTargetPath'}.intersection(item)
            and item.get('name',leaf) == leaf and path.is_file() and not path.is_symlink()
            and Path(unquote(uri.path)).resolve() == path.resolve(), ('wrong test artifact', leaf))
    digest = checksum(path)
    require(item.get('digest', digest) == digest
            and str(item.get('length', path.stat().st_size)) == str(path.stat().st_size), 'BEP file mismatch')
    return digest


def read(path, run, targets, exit_code, *, source=None):
    """Only 'test' supplies a source directory. Return completions and log identities."""
    require(source is None or exit_code == 0, 'test process failed')
    return _read(path, run, targets, exit_code, source, file_result, {})


def archived_tests(path, run, targets, exit_code, root, resolve, failures):
    """Diagnose a pinned archive, never promote a failing invocation to success."""
    require(root.is_absolute() and (exit_code == 3 if failures else exit_code == 0)
            and failures.keys() < set(targets)
            and all(type(code) is int and code > 0 for code in failures.values()), 'invalid archived status')
    completed, files = _read(path, run, targets, exit_code, root, resolve, failures)
    return dict(exit=exit_code, invocation=run, completed=completed, outputs=files, failures=failures)


def _read(path, run, targets, exit_code, source, resolve, failures):
    testing = source is not None
    require(type(exit_code) is int and targets and len(set(targets)) == len(targets)
            and re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', run), 'invalid invocation')
    started = finished = last = False
    pending_fetches = set()
    progress, fetches = set(), set()
    announced = None
    completed, configs, outputs = {}, {}, {}
    summarized, target_summaries = set(), set()
    payloads = {'started':'started', 'buildFinished':'finished', 'targetCompleted':'completed',
                'testResult':'testResult', 'testSummary':'testSummary', 'targetSummary':'targetSummary'}
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            event = decode(line)
            identity = event['id']
            require(not last and len(identity) == 1, 'ambiguous event or data past last message')
            last = event.get('lastMessage', False)
            require(type(last) is bool, 'invalid end marker')
            kind, key = next(iter(identity.items()))
            payload = payloads.get(kind)
            present = set(payloads.values()).intersection(event)
            require(present == ({payload} if payload else set()), ('conflicting build event', kind))
            if testing or not exit_code:
                require('aborted' not in event and 'failureDetail' not in event, 'aborted build event')
            # Bazel may fetch bzlmod dependencies while computing the main
            # repository mapping, before posting the invocation. Follow only
            # the announced progress / successful fetch chain up to Started.
            if not started and kind == 'progress':
                children = event.get('children', [])
                # Concurrent bzlmod producers can emit 1, 2, 0. Validate the
                # unique contiguous chain by opaqueCount at Started. Keep
                # the original order of all fetch, result and test events.
                index = key.get('opaqueCount',0)
                require(type(index) is int and index>=0 and index not in progress
                        and set(event) == {'id','progress','children'}
                        and key == (dict(opaqueCount=index) if index else {})
                        and isinstance(event['progress'],dict) and set(event['progress']) <= {'stderr','stdout'}
                        and all(isinstance(v,str) for v in event['progress'].values())
                        and isinstance(children,list) and children
                        and children[0] == dict(progress=dict(opaqueCount=index+1))
                        and type(children[0]['progress']['opaqueCount']) is int,
                        'invalid mapping progress')
                progress.add(index)
                for child in children[1:]:
                    if child == {'started':{}}:
                        require(announced is None, 'duplicate invocation announcement')
                        announced = index
                    else:
                        require(set(child) == {'fetch'} and set(child['fetch']) == {'url','downloader'}
                                and child['fetch']['downloader'] == 'HTTP'
                                and child['fetch']['url'].startswith('https://')
                                and child['fetch']['url'] not in fetches, 'invalid early dependency')
                        fetches.add(child['fetch']['url'])
                        pending_fetches.add(child['fetch']['url'])
                continue
            if not started and kind == 'fetch':
                require(set(event) == {'id','fetch'} and set(key) == {'url','downloader'}
                        and key['downloader']=='HTTP' and key['url'] in pending_fetches
                        and set(event['fetch']) == {'success'} and event['fetch']['success'] is True,
                        'unexpected or failed early dependency')
                pending_fetches.remove(key['url'])
                continue
            if kind == 'started':
                info = event['started']
                require(not started and key == {} and not pending_fetches
                        and (not progress or max(progress)==announced==len(progress)-1)
                        and info['uuid'] == run and info['buildToolVersion'] == '9.2.0'
                        and info['command'] == ('test' if testing else 'build'), 'wrong Bazel invocation')
                started = True
                continue
            require(started, 'missing invocation start')
            if not payload:
                continue
            require(not finished, 'late or repeated result')
            data = event[payload]
            require((not testing and exit_code) or 'failureDetail' not in data, 'failed build or test')
            if kind == 'buildFinished':
                code = data['exitCode']
                require(type(code.get('code',0)) is int and code.get('code',0) == exit_code
                        and (code['name'] == 'SUCCESS') == (exit_code == 0)
                        and (not failures or code['name'] == 'TESTS_FAILED')
                        and data.get('overallSuccess', exit_code == 0) is (exit_code == 0), 'contradictory process status')
                finished = True
                continue
            label = re.sub(r'^@{1,2}(?=//)', '', key['label'])
            if kind == 'targetCompleted' and key.get('aspect'):
                require((not testing and exit_code) or data.get('success') is True, 'failed aspect')
                continue
            require(label in targets and not key.get('aspect'), ('unexpected target', label))
            config = key['configuration']['id']
            require(isinstance(config,str) and config and configs.setdefault(label,config) == config, 'different target configuration')
            if kind == 'targetCompleted':
                ok = data.get('success',False)
                require(label not in completed and type(ok) is bool and (ok or exit_code)
                        and (not ok or 'failureDetail' not in data), ('bad target completion', label))
                completed[label] = ok
                continue
            require(completed.get(label) is True, 'status without successful target')
            expected_status = 'FAILED' if label in failures else 'PASSED'
            if kind == 'targetSummary':
                require(label not in target_summaries and data.get('overallBuildSuccess') is True
                        and (data.get('overallTestStatus') == expected_status if testing else
                             data.get('overallTestStatus','NO_STATUS') == 'NO_STATUS'), 'contradictory target status')
                target_summaries.add(label)
                continue
            require(testing, 'unexpected test')
            folder = source/'bazel-testlogs'/label[2:].replace(':','/').lstrip('/')
            if kind == 'testResult':
                execution = data.get('executionInfo', {})
                require(label not in outputs and data.get('status') == expected_status
                        and all(type(key[k]) is int and key[k] == 1 for k in ('run','shard','attempt'))
                        and data.get('cachedLocally',False) is False and execution.get('cachedRemotely',False) is False
                        and type(execution.get('exitCode',0)) is int and execution.get('exitCode',0) == failures.get(label,0),
                        ('nonpassing, cached or repeated test', label))
                files = {}
                for item in data['testActionOutput']:
                    leaf = item['name']
                    require(leaf not in files, 'duplicate test output')
                    if leaf in ('test.log', 'test.xml'):
                        files[leaf] = resolve(item, folder, leaf)
                require(files.keys() == {'test.log','test.xml'}, 'incomplete test output')
                outputs[label] = files
            else:
                match, other = (('failed','passed') if label in failures else ('passed','failed'))
                require(label in outputs and label not in summarized and data.get('overallStatus') == expected_status
                        and all(type(data.get(k)) is int and data[k] == 1
                                for k in ('runCount','attemptCount','totalRunCount'))
                        and type(data.get('shardCount',0)) is int and data.get('shardCount',0) in (0,1)
                        and type(data.get('totalNumCached',0)) is int and data.get('totalNumCached',0) == 0
                        and data.get(other,[]) == [] and len(data[match]) == 1
                        and resolve(data[match][0],folder,'test.log') == outputs[label]['test.log'],
                        ('inconsistent test summary', label))
                summarized.add(label)
    require(last and finished and completed and (exit_code or completed.keys() == set(targets))
            and (not testing or summarized == set(targets)), 'incomplete build results')
    return [[label,ok] for label,ok in completed.items()], outputs
