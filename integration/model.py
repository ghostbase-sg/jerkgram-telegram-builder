"""Exclusive macOS route. It needs the real decoder, model submodules and audio clips."""
import shutil
import subprocess

if __package__:
    from . import proof
else:
    import proof


def fixtures(source):
    def git(directory, *args):
        return subprocess.check_output(['git', *args], cwd=directory, text=True).strip()

    lock = proof.artifacts.load(proof.resources.LOCK)
    result = {}
    for name in ('tinyasr', 'tinylid'):
        path = 'third-party/' + name + '/' + name
        root = source / path
        expected = git(source, 'rev-parse', 'HEAD:' + path)
        proof.require(root.is_dir() and not root.is_symlink() and expected == lock['files'][path]
                      and git(root, 'rev-parse', 'HEAD') == expected
                      and not git(root, 'status', '--porcelain', '--untracked-files=no'), ('model revision', path))
        result[path] = expected
    for name in proof.MODEL_DATA:
        path = proof.artifacts.regular(source,name)
        if name in lock['blobs']:
            package, relative = name.rsplit('/',1)
            if '/models/' in name:
                package = package.removesuffix('/models')
                relative = 'models/' + relative
            proof.require(git(source/package, 'rev-parse', 'HEAD:'+relative) == lock['blobs'][name],
                          ('different model blob',name))
        result[name] = proof.artifacts.checksum(path)
    proof.require(result == lock['files'], 'unexpected fixture contents')
    proof.require(not git(source, 'diff', '--name-only', 'HEAD', '--', proof.ENGINE + '/Tests/Clips'), 'clip drift')
    return result


def run(manifest, source, evidence, scratch, bazel, write):
    target = proof.MODEL_TARGET
    required = proof.model_expected(manifest)
    data = fixtures(source)
    lock = proof.resources.pinned(manifest)
    proof.resources.overlay(source,lock)
    raw = scratch / 'model.zst'
    run_id = proof.bazel.invocation()
    cmd = [str(bazel), '--nosystem_rc', '--nohome_rc', '--output_base=' + str(scratch/'output'),
           'test', '-c', 'dbg', '--xcode_version=27.1', '--define=buildNumber=1',
           '--remote_cache=', '--remote_executor=', '--repository_cache=', '--jobs=6', '--local_test_jobs=1',
           '--@build_bazel_rules_swift//swift:copt=-enable-testing', '--test_output=all',
           '--nocache_test_results', '--test_timeout=600', '--test_filter=' + proof.MODEL_GROUP,
           '--test_env=JG_MODEL_RUN=' + run_id, *proof.bazel.flags(run_id,scratch/'model.jsonl'),
           '--materialize_param_files', '--execution_log_compact_file=' + str(raw), target]
    result = subprocess.run(cmd, cwd=source)
    write(evidence/'model-process.json',dict(invocation=run_id, exit=result.returncode, targets=[target]))
    folder = source / 'bazel-testlogs' / target[2:].replace(':', '/')
    for leaf in ('test.log', 'test.xml'):
        if (folder/leaf).is_file():
            shutil.copyfile(folder/leaf, evidence/('model-' + leaf))
        elif result.returncode == 0:
            raise ValueError(('successful process without a model receipt', leaf))
    result.check_returncode()
    rows, receipt = proof.test_run(source,scratch,evidence,'model',run_id,{target:'model'},required)
    write(evidence/'model-actions.json', rows)
    audit = proof.verify(rows, required, model=True)
    tested = proof.test_receipt(proof.MODEL_GROUP, evidence/'model-test.log', evidence/'model-test.xml',
                                proof.model_methods(), module=proof.test_module(rows, target),
                                wrapper=target[2:].replace(':', '/'))
    reads = proof.resources.usage(evidence/'model-test.log',evidence/'model-test.xml',run_id,lock)
    write(evidence/'model.json', dict(head=manifest['head'], target=target, exit=result.returncode, files=data,
                                      decoded=lock['decoded'], lock=proof.artifacts.checksum(proof.resources.LOCK),
                                      reads=reads, run=receipt, audit=audit, tested=tested))
    proof.check_model_evidence(evidence, manifest, source, scratch)
