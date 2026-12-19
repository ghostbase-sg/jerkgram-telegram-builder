"""Bind two filtered XCTest executions to a single, byte-identical built test bundle.

A failed test process may still have materialized a verified library and link.
This extractor returns no test verdict. The independent consumer must pass BEP,
the runner action and the structured and textual XCTest checks separately.
"""
import hashlib
from pathlib import Path
import subprocess

import proof

require = proof.require
fields, scalar, string = proof.fields, proof.scalar, proof.string
TARGET = '//AccumulatedTests:UIChecks'
LIB = TARGET+'Lib'
BUNDLE = TARGET+'.__internal__.__test_bundle'
DIRECTORY = '/bin/AccumulatedTests/UIChecks.__internal__.__test_bundle_archive-root/UIChecks.xctest'


def event_stream(stream, invocation):
    started = False
    seen = set()
    while (size:=proof.varint(stream)) is not None:
        require(0<size<=128*1024**2,'oversized execution record')
        raw = stream.read(size)
        require(len(raw)==size,'truncated execution record')
        row = fields(raw)
        idx = scalar(row,1,0)
        kind, = set(row)-{1}
        payload = scalar(row,kind)
        body = fields(payload)
        if idx:
            require(idx not in seen,'duplicate input')
            seen.add(idx)
        if kind==2:
            require(not started and string(body,4)==invocation and string(body,1).lower().replace('-','')=='sha256',
                    'different execution')
            started = True
        else:
            require(started,'missing execution header')
            yield idx,kind,body,payload


def tree_identity(stream, invocation, *, compiler=None):
    records, stages = {}, {}
    archive = link = tree = runner = objects = None
    for idx,kind,body,raw in event_stream(stream,invocation):
        if kind==3:
            name = string(body,1)
            if '/bin/AccumulatedTests/' in name:
                records[idx] = {(name,proof.digest(body,2))}
        elif kind==4 and string(body,1).endswith(DIRECTORY):
            require(idx and tree is None and not runner,'ambiguous XCTest tree')
            images = [fields(v) for v in body[2] if string(fields(v),1)=='UIChecks']
            image, = images
            tree = (string(body,1),hashlib.sha256(raw).hexdigest(),proof.digest(image,2),len(body[2]))
            records[idx] = {tree[:2]}
        elif kind==6:
            values = set()
            for item in proof.ids(body[4]+body[5]):
                values.update(records.get(item,()))
            if values:
                records[idx] = values
        elif kind==10:
            key = scalar(body,2,0)
            if key in records:
                records[idx] = records[key]
        elif kind==7:
            target, action = string(body,7),string(body,8)
            if target not in (LIB,BUNDLE,TARGET):
                continue
            inputs = records.get(scalar(body,4,0),set())
            if (target,action)==(TARGET,'TestRunner'):
                if Path(body[1][0].decode()).name=='generate-xml.sh':
                    continue
                require(runner is None and tree and tree[:2] in inputs and not scalar(body,12,0)
                        and Path(body[1][0].decode()).name=='test-setup.sh','wrong test runner inputs')
                runner = scalar(body,9,0)
                continue
            if (target,action) not in ((LIB,'SwiftCompile'),(LIB,'CppArchive'),
                                      (BUNDLE,'ObjcLink'),(BUNDLE,'BundleTreeApp')):
                continue
            require(compiler and runner is None and action not in stages and not scalar(body,9,0)
                    and string(body,10) in ('','SUCCESS') and string(body,11),'different test library build')
            stages[action] = proof.digest(body,16)
            outputs = set()
            for output in body[6]:
                outputs.update(records.get(scalar(fields(output),5,0),()))
            if action=='SwiftCompile':
                objects = {(name,v['sha256']) for name,v in compiler['objects'].items()}
                require(stages[action]==compiler['digest'] and objects and objects<=outputs,'different object producer')
            elif action=='CppArchive':
                require('SwiftCompile' in stages and objects<=inputs,'different archive objects')
                archive, = outputs
                require(archive[0].endswith('/libUIChecksLib.a'),'different archive')
            elif action=='ObjcLink':
                require(archive and archive in inputs,'missing library in link')
                link, = outputs
            else:
                require(link and tree and tree[:2] in outputs and
                        any(sha==link[1] and name.endswith('-intermediates/UIChecks') for name,sha in inputs),
                        'different linked executable in bundle')
    require(tree and (runner==0 and len(stages)==4 if compiler is not None else runner==0 and not stages),
            'wrong execution boundary')
    return tree


def replay(path, invocation, *, compiler=None):
    with subprocess.Popen(['zstd','-qdc',str(path)],stdout=subprocess.PIPE) as proc:
        with proc.stdout:
            tree = tree_identity(proc.stdout, invocation, compiler=compiler)
        require(proc.wait()==0,'incomplete action log')
        return tree
