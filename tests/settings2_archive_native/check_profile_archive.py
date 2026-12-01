#!/usr/bin/env python3
"""Native gate. Never substitute a Python store for the prepared Swift store."""
import ctypes
import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--source-root', type=Path, default=ROOT / 'work/swiftgram-src')
parser.add_argument('--sql-only', action='store_true')
args = parser.parse_args()
source = args.source_root.resolve()
store = source / 'submodules/TelegramCore/Sources/JerkgramProfileHistoryStore.swift'
cipher = source / 'submodules/sqlcipher'
with tempfile.TemporaryDirectory(prefix='archive-real-cipher-') as temporary:
    build = Path(temporary)
    crypto = ['-DSQLCIPHER_CRYPTO_CC=1'] if platform.system() == 'Darwin' else ['-DSQLCIPHER_CRYPTO_OPENSSL=1']
    libraries = ['-framework', 'Security', '-framework', 'CoreFoundation'] if platform.system() == 'Darwin' else ['-lcrypto', '-ldl', '-lpthread', '-lm']
    common = ['-DSQLITE_HAS_CODEC=1', '-DSQLITE_EXTRA_INIT=sqlcipher_extra_init', '-DSQLITE_EXTRA_SHUTDOWN=sqlcipher_extra_shutdown', '-DSQLITE_TEMP_STORE=2', '-DSQLITE_THREADSAFE=1', '-DSQLITE_OMIT_LOAD_EXTENSION=1', *crypto, '-I', str(cipher / 'PublicHeaders')]
    obj = build / 'sqlcipher.o'
    subprocess.run(['cc', '-c', '-fPIC', '-O2', *common, str(cipher / 'Sources/sqlite3.c'), '-o', str(obj)], check=True)
    # Exercise actual new SQL statements/constraints with actual pinned cipher.
    # This checks SQL syntax/transaction storage only, never Swift control flow.
    library = build / 'cipher.so'
    subprocess.run(['cc', '-dynamiclib' if platform.system() == 'Darwin' else '-shared', str(obj), *libraries, '-o', str(library)], check=True)
    db = ctypes.CDLL(str(library))
    db.sqlite3_open.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
    db.sqlite3_exec.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    db.sqlite3_close.argtypes = [ctypes.c_void_p]
    handle = ctypes.c_void_p()
    assert db.sqlite3_open(str(build / 'probe.sqlite').encode(), ctypes.byref(handle)) == 0
    def execute(sql):
        assert db.sqlite3_exec(handle, sql.encode(), None, None, None) == 0, sql
    execute('PRAGMA key="x\'' + bytes(range(32)).hex() + '\'"')
    execute('PRAGMA cipher_plaintext_header_size=0')
    execute('PRAGMA journal_mode=WAL')
    schema = re.findall(r'self\.execute\("(CREATE [^"\\]+)"\)', store.read_text())
    assert len(schema) == 14, ('unexpected explicit schema inventory', len(schema))
    for statement in schema:
        execute(statement)
    execute("INSERT INTO archive_record_ids VALUES('origin:events:1','events',99,x'000102')")
    execute('BEGIN IMMEDIATE')
    execute("INSERT INTO archive_record_ids VALUES('origin:events:2','events',100,x'00')")
    execute('ROLLBACK')
    # Reinsert proves the rollback removed the identity, not just the history.
    execute("INSERT INTO archive_record_ids VALUES('origin:events:2','events',100,x'00')")
    assert db.sqlite3_exec(handle, b"INSERT INTO archive_record_ids VALUES('origin:events:1','events',101,x'ff')", None, None, None) != 0
    # New manual clear uses this live connection and preserves watches/metadata.
    execute("INSERT INTO watched VALUES(22,1,x'7b7d')")
    execute("INSERT INTO events(peer_id,observed_at_ms,kind,source,payload,changed_fields) VALUES(22,1,'snapshot','test',x'7b7d',x'5b5d')")
    clear_method = store.read_text().split('    func clearHistory(', 1)[1].split('    func archiveExport(', 1)[0]
    tables = re.search(r'for table in \[(.*?)\]', clear_method).group(1)
    execute('BEGIN IMMEDIATE')
    for table in re.findall(r'"([a-z_]+)"', tables):
        execute('DELETE FROM ' + table)
    for statement in re.findall(r'self.execute\("((?:DELETE|INSERT)[^"\\]+)"\)', clear_method):
        execute(statement)
    execute('COMMIT')
    execute('PRAGMA wal_checkpoint(TRUNCATE)')
    execute('VACUUM')
    execute('PRAGMA wal_checkpoint(TRUNCATE)')
    rows = []
    callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_char_p), ctypes.POINTER(ctypes.c_char_p))
    @callback_type
    def collect(_, count, values, names):
        rows.append([values[i].decode() if values[i] else None for i in range(count)])
        return 0
    assert db.sqlite3_exec(handle, b"SELECT (SELECT count(*) FROM events),(SELECT count(*) FROM watched),(SELECT value FROM metadata WHERE key='manual_history_clear')", ctypes.cast(collect, ctypes.c_void_p), None, None) == 0
    assert rows == [['0', '1', '1']], rows
    print('PASS actual SQLCipher manual-clear SQL, watch preservation, marker, checkpoint and vacuum (Swift execution separate)')
    db.sqlite3_close(handle)
    assert not (build / 'probe.sqlite').read_bytes().startswith(b'SQLite format 3')
    print('PASS actual pinned SQLCipher prepared schema, identity uniqueness and transactional rollback SQL (not Swift codec execution)')
    swift = os.environ.get('SWIFTC') or shutil.which('swiftc')
    if args.sql_only:
        print('SQL-only probe requested; Swift codec execution NOT RUN')
    elif not swift:
        raise RuntimeError('Swift compiler required for logical archive native gate; NOT RUN')
    else:
        header = cipher / 'PublicHeaders/sqlcipher/sqlite3.h'
        (build / 'module.modulemap').write_text('module sqlcipher [system] { header "' + str(header) + '" export * }\n')
        subprocess.run([swift, '-I', str(build), str(store), *map(str, sorted((source / 'submodules/JerkgramCore/Sources').glob('*.swift'))), str(Path(__file__).with_name('ProfileArchiveTests.swift')), str(obj), *libraries, '-o', str(build / 'test')], check=True)
        subprocess.run([str(build / 'test')], check=True)
