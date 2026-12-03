"""Read Swift actions from the pinned Bazel 9.2 ExecLogEntry schema."""
from collections import defaultdict
import io
import subprocess


def varint(stream):
    byte = stream.read(1)
    if not byte:
        return None
    result = 0
    shift = 0
    while byte[0] & 128:
        result |= (byte[0] & 127) << shift
        shift += 7
        byte = stream.read(1)
        if not byte:
            raise ValueError("Truncated protobuf varint")
    return result | (byte[0] << shift)


def fields(data):
    stream = io.BytesIO(data)
    result = defaultdict(list)
    while (tag := varint(stream)) is not None:
        field, wire = divmod(tag, 8)
        if wire == 0:
            value = varint(stream)
            if value is None:
                raise ValueError("Missing protobuf value")
        elif wire == 2:
            size = varint(stream)
            value = stream.read(size)
            if len(value) != size:
                raise ValueError("Truncated protobuf field")
        else:
            raise ValueError(f"Unexpected protobuf wire type {wire}")
        result[field].append(value)
    return result


def first(record, number, default=b""):
    return record[number][0] if record[number] else default


def ids(record, number):
    for value in record[number]:
        if isinstance(value, int):
            yield value
            continue
        stream = io.BytesIO(value)
        while (item := varint(stream)) is not None:
            yield item


def swift_actions(log, targets):
    files, sets, actions = {}, {}, {}
    with subprocess.Popen(["zstd", "-dc", str(log)], stdout=subprocess.PIPE) as proc:
        while (size := varint(proc.stdout)) is not None:
            data = proc.stdout.read(size)
            if len(data) != size:
                raise ValueError("Truncated execution record")
            entry = fields(data)
            key = first(entry, 1, 0)
            if entry[3]:
                file = fields(first(entry, 3))
                files[key] = (first(file, 1).decode(),
                              first(fields(first(file, 2)), 1).decode())
            elif entry[6]:
                group = fields(first(entry, 6))
                sets[key] = (tuple(ids(group, 5)), tuple(ids(group, 4)))
            elif entry[7]:
                spawn = fields(first(entry, 7))
                label = first(spawn, 7).decode().removeprefix("@@")
                if label not in targets or first(spawn, 8) != b"SwiftCompile":
                    continue
                if label in actions:
                    raise ValueError(f"Multiple SwiftCompile actions for {label}")
                outputs = dict(files[item] for output in spawn[6]
                               for item in ids(fields(output), 5) if item in files)
                pending = [first(spawn, 4, 0)]
                visited, inputs = set(), {}
                while pending:
                    node = pending.pop()
                    if not node or node in visited:
                        continue
                    visited.add(node)
                    direct, transitive = sets[node]
                    inputs.update(files[item] for item in direct if item in files)
                    pending.extend(transitive)
                metrics = fields(first(spawn, 18))
                duration = fields(first(metrics, 1))
                actions[label] = dict(
                    digest=first(fields(first(spawn, 16)), 1).decode(),
                    runner=first(spawn, 11).decode(), hit=bool(first(spawn, 12, 0)),
                    seconds=first(duration, 1, 0) + first(duration, 2, 0) / 1e9,
                    peak_memory_bytes=first(metrics, 21, 0),
                    swiftmodule_inputs={p: h for p, h in inputs.items() if p.endswith(".swiftmodule")},
                    outputs=outputs,
                )
        if proc.wait():
            raise RuntimeError(f"Could not decompress {log}")
    if actions.keys() != set(targets) or any(not row["digest"] for row in actions.values()):
        raise RuntimeError(f"Expected {sorted(targets)} in {log}, got {sorted(actions)}")
    return actions
