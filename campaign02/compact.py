"""Read pinned Bazel 9.2 compact execution log (generic spawn metadata only)."""
from collections import defaultdict
from io import BytesIO
import subprocess

def varint(stream):
    result = 0
    for shift in range(0, 70, 7):
        b = stream.read(1)
        if not b:
            if shift == 0:
                return None
            raise ValueError("truncated varint")
        result |= (b[0] & 127) << shift
        if b[0] < 128:
            return result
    raise ValueError("invalid varint")

def fields(data):
    result = defaultdict(list)
    stream = BytesIO(data)
    while (tag := varint(stream)) is not None:
        number, wire = divmod(tag, 8)
        if wire == 0:
            value = varint(stream)
        elif wire == 2:
            size = varint(stream)
            if size is None:
                raise ValueError("missing field length")
            value = stream.read(size)
            if len(value) != size:
                raise ValueError("truncated field")
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            value = stream.read(size)
            if len(value) != size:
                raise ValueError("truncated fixed field")
        else:
            raise ValueError(f"unknown wire type {wire}")
        if value is None:
            raise ValueError("missing field")
        result[number].append(value)
    return result

def first(d, n, default=b""):
    return d[n][0] if d[n] else default

def txt(record, n):
    return first(record, n).decode("utf-8", errors="replace")

def read_actions(path):
    actions = []
    with subprocess.Popen(["zstd", "-dc", str(path)], stdout=subprocess.PIPE) as proc:
        while (size := varint(proc.stdout)) is not None:
            data = proc.stdout.read(size)
            if len(data) != size:
                raise ValueError("truncated log entry")
            row = fields(data)
            if not row[7]:
                continue
            spawn = fields(first(row, 7))
            metrics = fields(first(spawn, 18))
            duration = fields(first(metrics, 1))
            digest = fields(first(spawn, 16))
            actions.append({
                "target": txt(spawn, 7), "mnemonic": txt(spawn, 8),
                "digest": txt(digest, 1), "runner": txt(spawn, 11),
                "cache_hit": bool(first(spawn, 12, 0)),
                "seconds": first(duration, 1, 0) + first(duration, 2, 0) / 1e9,
            })
        if proc.wait() != 0:
            raise RuntimeError("zstd decompression failed")
    return actions
