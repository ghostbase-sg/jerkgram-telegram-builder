#!/usr/bin/env python3
"""Execute the real prepared C extractor against pinned MiniZip, never a model."""
import argparse
import ctypes
import platform
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--source-root', type=Path, default=ROOT / 'work/swiftgram-src')
parser.add_argument('--prepared-root', type=Path)
args = parser.parse_args()
prepared = (args.prepared_root or args.source_root).resolve()
helper = prepared / 'third-party/ZipArchive/Sources/JerkgramBoundedZip.m'
assert helper.is_file(), 'RED: bounded production extractor not implemented'
dependency = args.source_root.resolve() / 'third-party/ZipArchive/Sources/minizip'
with tempfile.TemporaryDirectory(prefix='jerkgram-zip-native-') as temporary:
    root = Path(temporary)
    library = root / 'extract.so'
    sources = [str(p) for p in sorted(dependency.glob('*.c')) if p.name not in ('mz_crypt_apple.c', 'mz_strm_wzaes.c', 'mz_strm_pkcrypt.c')]
    # macOS exposes iconv through a separate system library; glibc includes it.
    platform_libraries = ['-liconv'] if platform.system() == 'Darwin' else []
    subprocess.run(['cc', '-shared', '-fPIC', '-O2', '-DHAVE_ZLIB', '-DMZ_ZIP_NO_ENCRYPTION', '-DHAVE_STDINT_H', '-DHAVE_INTTYPES_H', '-I', str(dependency.parent), '-I', str(dependency.parents[1] / 'PublicHeaders'), '-I', str(prepared / 'third-party/ZipArchive/PublicHeaders'), '-x', 'c', str(helper), *sources, '-lz', *platform_libraries, '-o', str(library)], check=True)
    native = ctypes.CDLL(str(library))
    extract = native.JerkgramExtractBoundedZip
    extract.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint64, ctypes.c_uint32]
    extract.restype = ctypes.c_int
    def run(name, entries, *, valid=False, budget=1024, count=100, patch=None):
        archive = root / (name + '.zip')
        output = root / name
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            for key, value in entries:
                z.writestr(key, value)
        if patch:
            archive.write_bytes(patch(archive.read_bytes()))
        result = extract(str(archive).encode(), str(output).encode(), budget, count)
        assert (result == 0) == valid, (name, result)
        return output
    result = run('good', [('accounts/', b''), ('accounts/1/a', b'bytes'), ('manifest.json', b'{}')], valid=True)
    assert (result / 'accounts/1/a').read_bytes() == b'bytes'
    # Existing directory must never become an extraction destination.
    assert extract(str(root / 'good.zip').encode(), str(result).encode(), 1024, 100) != 0
    for index, name in enumerate(['../escape', '/absolute', 'a/../b', 'a/./b', 'a//b', 'a\\b', 'C:drive', 'a/']):
        value = b'x' if name == 'a/' else b'bad'
        run('path' + str(index), [(name, value)])
    for mode in [stat.S_IFLNK, stat.S_IFIFO, stat.S_IFSOCK, stat.S_IFCHR]:
        info = zipfile.ZipInfo('special')
        info.create_system = 3
        info.external_attr = (mode | 0o777) << 16
        run('type' + str(mode), [(info, b'../outside')])
    run('duplicate', [('a', b'1'), ('a', b'2')])
    run('collision', [('a', b'1'), ('a/b', b'2')])
    run('collision-reverse', [('a/b', b'1'), ('a', b'2')])
    separated = run('collision-separated', [('a', b'1'), ('a-a', b'2'), ('a/b', b'3')])
    assert not separated.exists(), 'file/ancestor collisions must fail before extraction'
    run('oversize', [('a', b'A' * 2048)])
    run('aggregate', [('a', b'A' * 600), ('b', b'B' * 600)])
    run('count', [('a', b'1'), ('b', b'2')], count=1)
    def nul(data):
        # Retain length but introduce embedded NUL in both names.
        return data.replace(b'abc', b'a\x00c')
    run('nul', [('abc', b'bad')], patch=nul)
    def crc(data):
        b = bytearray(data)
        at = b.index(b'PK\x01\x02')
        struct.pack_into('<I', b, at + 16, 0x12345678)
        return bytes(b)
    run('crc', [('a', b'contents')], patch=crc)
    def understated(data):
        b = bytearray(data)
        at = b.index(b'PK\x01\x02')
        struct.pack_into('<I', b, at + 24, 1)
        return bytes(b)
    run('actual-budget', [('a', b'A' * 2048)], budget=16, patch=understated)
    assert not (root / 'escape').exists()
    print('PASS real pinned MiniZip bounded extraction: safe files, paths, types, collisions, count, declared/actual budgets, NUL and CRC')
print('This runner proves native C extraction only; Swift/app/device results are separate')
