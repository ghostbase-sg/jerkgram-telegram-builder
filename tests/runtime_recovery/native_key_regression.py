#!/usr/bin/env python3
"""Run the actual native key owner against disposable test roots; never account data."""
import ctypes, pathlib, subprocess, tempfile, sys
src=pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as temp:
    base=pathlib.Path(temp)
    lib=base/('native.dylib' if sys.platform=='darwin' else 'native.so')
    link_flag='-dynamiclib' if sys.platform=='darwin' else '-shared'
    subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror',link_flag,'-fPIC',str(src),'-o',str(lib)],check=True)
    native=ctypes.CDLL(str(lib))
    random=ctypes.CFUNCTYPE(ctypes.c_bool,ctypes.POINTER(ctypes.c_uint8),ctypes.c_size_t)
    @random
    def fill(out,n):
        for i in range(n): out[i]=(i+11)%256
        return True
    f=native.JerkgramLoadNativeKeyFile
    f.argtypes=[ctypes.c_char_p,ctypes.POINTER(ctypes.c_uint8),random]
    f.restype=ctypes.c_bool
    def load(p):
        out=(ctypes.c_uint8*48)()
        return f(str(p).encode(),out,fill),bytes(out)
    def root(name):
        p=base/name/'telegram-data';p.mkdir(parents=True);return p
    def diag(p):
        d=p/'jerkgram-extension-diagnostics';d.mkdir()
        (d/'app.json').write_text('{"schemaVersion":2,"stage":"container"}')
        return d
    failures=[]
    def check(name,ok):
        print('PASS' if ok else 'FAIL',name)
        if not ok: failures.append(name)
    p=root('clean');ok,key=load(p)
    check('clean key generation',ok and len((p/'.tempkey').read_bytes())==48)
    p=root('build202');d=diag(p);old=(d/'app.json').read_bytes();ok,key=load(p)
    check('actual Build202 diagnostics-before-key order',ok and (p/'.tempkey').exists() and (d/'app.json').read_bytes()==old)
    p=root('existing');d=diag(p);original=bytes(range(48));(p/'.tempkey').write_bytes(original);ok,key=load(p)
    check('existing key preserved',ok and key==original and (p/'.tempkey').read_bytes()==original)
    p=root('unknown');(p/'accounts-metadata').mkdir();ok,key=load(p)
    check('unidentified owner fails closed',not ok and not (p/'.tempkey').exists())
    p=root('legacy-unknown');(p/'.tempkey').write_bytes(bytes(range(32)));(p/'account-1').mkdir();ok,key=load(p)
    check('legacy key + existing data fail closed',not ok and (p/'.tempkey').read_bytes()==bytes(range(32)))
    p=root('unsafe-diagnostic-entry');d=diag(p);(d/'unknown').write_bytes(b'x');ok,key=load(p)
    check('diagnostics with unknown child fail closed',not ok and not (p/'.tempkey').exists())
    p=root('unsafe-diagnostic-link');(p/'jerkgram-extension-diagnostics').symlink_to(base,target_is_directory=True);ok,key=load(p)
    check('diagnostic symlink fail closed',not ok and not (p/'.tempkey').exists())
    p=root('unsafe-role-link');d=diag(p);(d/'app.json').unlink();(d/'app.json').symlink_to(base/'clean'/'telegram-data'/'.tempkey');ok,key=load(p)
    check('diagnostic role symlink fail closed',not ok and not (p/'.tempkey').exists())
    p=root('new-owner');outside=p.parent/'jerkgram-extension-diagnostics';outside.mkdir();(outside/'app.json').write_text('{}');ok,key=load(p)
    check('new diagnostic owner does not provision native root',ok and (outside/'app.json').exists())
    p=root('oversized-receipt');d=diag(p);(d/'app.json').write_bytes(b'x'*8193);ok,key=load(p)
    check('oversized legacy diagnostic entry rejected',not ok and not (p/'.tempkey').exists())
    p=root('hardlink');d=diag(p);(d/'app.json').unlink();(d/'app.json').hardlink_to(base/'clean'/'telegram-data'/'.tempkey');ok,key=load(p)
    check('legacy diagnostic hardlink rejected',not ok and not (p/'.tempkey').exists())
    p=root('legacy-fresh');d=diag(p);(p/'.tempkey').write_bytes(bytes(range(32)));ok,key=load(p)
    check('legacy 32-byte key preserved in otherwise fresh root',ok and key[:32]==bytes(range(32)))
    sys.exit(bool(failures))
