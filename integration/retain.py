"""Keep original execution logs and selected compiler outputs for offline investigation.

A retained file is never evidence of an action on its own. Revalidation must
join the original invocation, BEP, compact log, trusted source and file digests.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import proof

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'campaign02'))
from prepare import SOURCE, SCRATCH, EVIDENCE, write_json


def capture(simulator):
    if not (EVIDENCE/'verified.json').exists():
        return
    manifest = proof.artifacts.load(EVIDENCE/'verified.json')
    graph = proof.expected(manifest, simulator=simulator)
    if simulator:
        import native_extra
        graph.update(proof.model_expected(manifest))
        graph.update(native_extra.settings_owners(proof, manifest))
    stems = {Path(p).stem for paths in graph.values() for p in paths}
    stems.update(t.split(':')[1] for t in graph)
    stems.update('lib'+t.split(':')[1] for t in graph)
    packages = {t[2:].split(':')[0] for t in graph}
    selected = set()
    for file in SCRATCH.iterdir():
        if file.is_file() and file.suffix in ('.zst','.jsonl'):
            shutil.copyfile(file, EVIDENCE/file.name)
    if not (SOURCE/'bazel-out').is_dir():
        return
    for path, folders, files in os.walk(SOURCE/'bazel-out'):
        folders[:] = [d for d in folders if not d.endswith(('.runfiles','.app','.xctest','.framework','.dSYM'))]
        directory = Path(path).relative_to(SOURCE)
        if len(directory.parts)<4 or directory.parts[2] != 'bin':
            continue
        package = '/'.join(directory.parts[3:])
        if not any(package == p or package.startswith(p+'/') for p in packages):
            continue
        for name in files:
            if name.endswith('.ipa'):
                raise ValueError('unexpected packaged application')
            if (name.endswith(('.params','.json','.rsp','.vfsoverlay','.yaml','.yml','.filelist','.swiftfilelist'))
                    or '.params-' in name or name.endswith(('.o','.d')) and
                    Path(name[:-2]).stem in stems):
                file = directory/name
                if (SOURCE/file).is_file() and not (SOURCE/file).is_symlink():
                    selected.add(str(file))
    if selected:
        names = sorted(selected)
        write_json(EVIDENCE/'retained.json',dict(files=len(names),bytes=sum((SOURCE/n).stat().st_size for n in names)))
        with subprocess.Popen(['tar','-cf','-','--null','-T','-'],cwd=SOURCE,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as tar:
            with subprocess.Popen(['zstd','-q','-1','-o',str(EVIDENCE/'compiler.tar.zst')],stdin=tar.stdout) as zstd:
                tar.stdout.close()
                tar.stdin.write(('\0'.join(names)+'\0').encode())
                tar.stdin.close()
                if tar.wait() or zstd.wait():
                    raise ValueError('incomplete compiler archive')


if __name__ == '__main__':
    capture(sys.argv[1]=='simulator')
