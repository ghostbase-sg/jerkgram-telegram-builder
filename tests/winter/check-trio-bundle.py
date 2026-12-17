"""Read-only inventory of a built .app directory or IPA, without launching or signing."""
from pathlib import Path
import hashlib, json, sys, zipfile

import struct
import zlib


def pixels(data):
    """Decode 512x512 noninterlaced RGBA8 or Apple raw-deflate premultiplied BGRA8."""
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('PNG signature')
    pos = 8
    apple = header = False
    payload = bytearray()
    while True:
        size, kind = struct.unpack_from('>I4s', data, pos)
        body = data[pos+8:pos+8+size]
        pos += size + 12
        if zlib.crc32(kind + body) != struct.unpack_from('>I', data, pos-4)[0]:
            raise ValueError('PNG CRC')
        if kind == b'CgBI' and not header and not apple:
            apple = True
        elif kind == b'IHDR' and not header:
            if struct.unpack('>IIBBBBB', body) != (512, 512, 8, 6, 0, 0, 0):
                raise ValueError('Unexpected poster format')
            header = True
        elif kind == b'IDAT' and header:
            payload.extend(body)
        elif kind == b'IEND' and not size and pos == len(data):
            break
        elif kind[:1].isupper() and kind != b'PLTE':
            raise ValueError('Unexpected PNG chunk')
    stream = zlib.decompressobj(-15 if apple else 15)
    rows = stream.decompress(payload, 512 * 2049 + 1)
    if not stream.eof or stream.unused_data or len(rows) != 512 * 2049:
        raise ValueError('Bad PNG stream')
    out = bytearray()
    prev = bytes(2048)
    for start in range(0, len(rows), 2049):
        mode = rows[start]
        row = rows[start+1:start+2049]
        if mode > 4:
            raise ValueError('Bad PNG filter')
        if mode:
            row = bytearray(row)
            for i, x in enumerate(row):
                a, b, c = row[i-4] if i >= 4 else 0, prev[i], prev[i-4] if i >= 4 else 0
                if mode == 4:
                    da, db, dc = abs(b-c), abs(a-c), abs(a+b-2*c)
                    predict = a if da <= db and da <= dc else b if db <= dc else c
                else:
                    predict = a if mode == 1 else b if mode == 2 else (a+b)//2
                row[i] = (x + predict) & 255
        out.extend(row)
        prev = row
    if apple:
        out[0::4], out[2::4] = out[2::4], out[0::4]
    return out, apple


def verify_poster(original, built):
    ref, premult = pixels(original)
    actual, apple = pixels(built)
    if premult or ref[3::4] != actual[3::4]:
        raise ValueError('Poster alpha mismatch')
    if ref == actual and not apple:
        return
    for i in range(0, len(ref), 4):
        alpha = ref[i+3]
        for j in range(i, i+3):
            if apple:
                if abs((ref[j]*alpha + 127)//255 - actual[j]) > 1:
                    raise ValueError('Poster premultiplied color mismatch')
            elif alpha and ref[j] != actual[j]:
                raise ValueError('Poster color mismatch')


if len(sys.argv) != 2:
    raise SystemExit('Pass the built .app or an IPA')
artifact = Path(sys.argv[1])
root = Path(__file__).resolve().parents[2]
refs = root/'patches/settings2-13.5/trio'
if refs.is_dir():
    release = refs/'release.json'
else:
    refs = root/'submodules/TelegramUI/Resources'
    release = root/'docs/winter/release.json'
if hashlib.sha256(release.read_bytes()).hexdigest() != 'ad758a7ce270282dc55e3497edf0e45449c4bd6e60307af63b3fed1058f78de6':
    raise SystemExit('Incorrect release index')
index = json.loads(release.read_bytes())
if artifact.is_dir():
    names = [p.relative_to(artifact).as_posix() for pattern in ('JGTrio1-*', 'JGEx1-*') for p in artifact.rglob(pattern)]
    def read(name):
        return (artifact/name).read_bytes()
else:
    archive = zipfile.ZipFile(artifact)
    roots = {n.split('/')[1] for n in archive.namelist() if n.startswith('Payload/') and n.split('/')[1].endswith('.app')}
    if len(roots) != 1:
        raise SystemExit('Expected exactly one app at Payload root')
    prefix = 'Payload/'+roots.pop()+'/'
    names = [n[len(prefix):] for n in archive.namelist() if n.startswith(prefix) and Path(n).name.startswith(('JGTrio1-', 'JGEx1-'))]
    def read(name):
        return archive.read(prefix+name)

check = {}
for d in index['decorations']:
    stem = 'JGTrio1-'+d['id'].split('.')[1]+'-'
    check[stem+'Poster.png'] = d['posterSHA256']
    for key, clip in d['clips'].items():
        check[stem+key+'.tgs'] = clip['tgsSHA256']
exclusive = (refs/'resources.json').read_bytes()
if hashlib.sha256(exclusive).hexdigest() != 'c62fef84aa0c8a4be28b6400dfc8efae6da3e8db0997e44cdd2c73362ef393a6':
    raise SystemExit('Incorrect exclusive resource index')
check.update({r['bundleName']: r['sha256'] for r in json.loads(exclusive)['runtime']})
if len(check) != 77 or sorted(names) != sorted(check):
    raise SystemExit(f'Expected 77 unique root resources. Missing {set(check)-set(names)}, extra {set(names)-set(check)}, count {len(names)}')
for name, digest in check.items():
    if name.endswith('.png'):
        ref = (refs/name).read_bytes()
        if hashlib.sha256(ref).hexdigest() != digest:
            raise SystemExit('Wrong reference '+name)
        try:
            verify_poster(ref, read(name))
        except (ValueError, struct.error, zlib.error) as error:
            raise SystemExit(name+' '+str(error))
    elif hashlib.sha256(read(name)).hexdigest() != digest:
        raise SystemExit('Byte mismatch '+name)
print('PASS bundle paths, 70 TGS hashes and 7 decoded posters')
