"""Replay the archived Bazel result and match all thirteen links before packaging."""
from pathlib import Path
import subprocess
import zipfile

if __package__:
    from . import alpha_build as build, proof
else:
    import alpha_build as build
    import proof

digest, fields, scalar, string, varint = proof.digest, proof.fields, proof.scalar, proof.string, proof.varint
require, load = proof.require, proof.artifacts.load
# This exact job completed Bazel with exit 0. Its BEP reader rejected the
# 1,2,0 ordering of events before Started. Never recover an arbitrary failed job.
RUN = 49526709923
JOB = 152480041910
BUILDER = 'e59cc0da8d66aa257ed701ccbc9e6261fb6ee2c3'
EVIDENCE = (16876177830,8011758,'62960b0185895c5736516a513c7e25792cf8a3e0c5f3503e6e40774b24d00fb7')


def link_outputs(stream, invocation):
    kinds, files, results = {}, {}, {}
    actions = set()
    started = False
    while (length := varint(stream)) is not None:
        require(0 < length <= 128*1024**2, 'invalid execution record length')
        data = stream.read(length)
        require(len(data)==length, 'truncated record')
        row = fields(data)
        key = scalar(row,1,0)
        kind, = set(row)-{1}
        body = fields(scalar(row,kind))
        if key:
            require(key not in kinds, 'duplicate record')
            kinds[key] = kind
        if kind==2:
            require(not started and string(body,4)==invocation and
                    string(body,1).lower().replace('-','')=='sha256','unexpected invocation')
            started = True
            continue
        require(started, 'missing invocation')
        if kind==3:
            path = string(body,1)
            if path.startswith('bazel-out/') and '/bin/Telegram/' in path:
                files[key] = path,digest(body,2)
        elif kind==7:
            target = string(body,7).lstrip('@')
            if not target.startswith('//Telegram:') or string(body,8) not in ('ObjcLink','CppLink'):
                continue
            action = digest(body,16)
            require(action and target not in results and action not in actions and scalar(body,9,0)==0
                    and string(body,10) in ('','SUCCESS') and string(body,11),'failed or repeated link')
            actions.add(action)
            output, = proof.object_outputs(body,kinds,files).items()
            require(len(body[6])==1, 'ambiguous link output')
            results[target] = (action,string(body,11),*output)
    require(started and results, 'missing link log')
    return results


def replay(pin, archive, work):
    expected = pin['evidence']
    require((archive.stat().st_size,build.checksum(archive))==(expected['bytes'],expected['sha256']),
            'different application evidence')
    work.mkdir()
    with zipfile.ZipFile(archive) as z:
        names = ('app-process.json','app.jsonl','app.zst','alpha-inputs.json','verified.json','application.sha256',
                 'app-verified.json')
        for name in names:
            member, = [v for v in z.infolist() if v.filename==name]
            (work/name).write_bytes(z.read(member))
    process = load(work/'app-process.json')
    verified = load(work/'app-verified.json')
    require(verified['builder']==pin['builder'] and (verified['source_run'],verified['attempt'])==(str(pin['run']),str(pin['attempt']))
            and proof.artifacts.equal({k:verified[k] for k in process},process)
            and verified['links']==13 and {k:v['sha256'] for k,v in verified['bundles'].items()}==pin['images'],
            'conflicting producer inspection')
    source = load(work/'verified.json')
    config = load(work/'alpha-inputs.json')
    application = load(build.HERE/'application-source.json')
    projected = dict(source['files'],**application['files'])
    projected[build.OWNER] = '5a306e011ac4a759f192e44553b90c95c9e993a480cbc7685c78c870fbdb6975'
    require(process['flags'].count('--define=buildNumber='+build.NUMBER)==1
            and [arg for arg in process['flags'] if arg.startswith('--ios_multi_cpus=')]==['--ios_multi_cpus=arm64']
            and source==load(build.HERE/'source.json') and
            source['head']==application['base'] and process['head']==application['head']==pin['candidate'] and process['bundle']==build.HOST and
            process['target']==build.APP and process['invocation']==pin['invocation'] and
            proof.artifacts.equal(process['exit'],0) and build.checksum(work/'alpha-inputs.json')==pin['configuration']
            and config['source']==application and config['files']==projected
            and build.checksum(build.HERE/'application.patch')==application['patch']==pin['patch']
            and (work/'application.sha256').read_text().split()==[pin['tree'],'application.tar.zst'],
            'different application, inputs or command')
    completed,_ = proof.bazel.read(work/'app.jsonl',process['invocation'],[build.APP],process['exit'])
    require(proof.artifacts.equal(completed,[[build.APP,True]]),'missing build completion')
    with subprocess.Popen(['zstd','-qdc',str(work/'app.zst')],stdout=subprocess.PIPE) as proc:
        with proc.stdout:
            links = link_outputs(proc.stdout,process['invocation'])
        require(proc.wait()==0,'interrupted linker evidence')
    targets = {build.HOST:build.APP}
    ext = {'SiriIntents':'IntentsExtension','NotificationService':'NotificationServiceExtensionv1'}
    for suffix in build.EXTENSIONS:
        targets[build.HOST+'.'+suffix] = '//Telegram:'+ext.get(suffix,suffix+'Extension')
    for suffix in build.FRAMEWORKS:
        targets[build.HOST+'.'+suffix] = '//Telegram:'+suffix+('' if suffix.endswith('Framework') else 'Framework')
    require(len(links)==len(targets)==len(set(pin['images'].values()))==13 and
            set(links)==set(targets.values()) and targets.keys()==pin['images'].keys()
            and all(links[label][-1]==pin['images'][key] for key,label in targets.items()),
            'actual link outputs differ from the approved binaries')
    print('Replayed original Bazel 9.2 invocation, target success and all 13 linker output digests')
    return links
