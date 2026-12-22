"""Static evidence for the Files initializer in a thin arm64 TelegramUI image.

Parse addresses from the image. No external disassembler, fixed offsets or code
execution. This is a conservative build gate, not a proof of runtime readiness.
"""
from bisect import bisect_right
import struct
import sys

SPEECH = b"/System/Library/Frameworks/Speech.framework/Speech"
ANALYZER = b"$s6Speech13AnalyzerInputVMa"
PICKER = b"FilePickerFix.dylib"
FAILURE = b"Jerkgram: FilePickerFix unavailable, using native copy-in"
VERSION = b"___isPlatformVersionAtLeast"
IMP = b"_class_getMethodImplementation"
APPEND = b"_$s10Foundation3URLV22appendingPathComponentyACSSF"
PATH = b"_$s10Foundation3URLV4pathSSvg"
UTF8 = b"_$sSS11utf8CStrings15ContiguousArrayVys4Int8VGvg"
LOG = b"_$s10Foundation5NSLogyySS_s7CVarArg_pdtF"
C_IMPORTS = {b"_dlopen", b"_dlsym", b"_dlclose", IMP, b"_NSSelectorFromString"}
IMPORTS = C_IMPORTS | {APPEND, PATH, UTF8, LOG}


def require(condition, reason):
    if not condition:
        raise ValueError("FilePickerFix loader evidence: " + reason)


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def section_map(data, commands):
    sections = {}
    base = None
    for cmd, pos, size in commands:
        if cmd != 0x19:  # LC_SEGMENT_64
            continue
        require(size >= 72, "truncated segment")
        seg, vm, length, fo, file_size = struct.unpack_from("<16s4Q", data, pos + 8)
        segment = seg.rstrip(b"\0")
        if segment not in (b"__TEXT", b"__DATA_CONST"):
            continue
        require(fo + file_size <= len(data), "invalid segment")
        if segment == b"__TEXT":
            require(base is None, "duplicate text segment")
            base = vm
        count, = struct.unpack_from("<I", data, pos + 64)
        require(72 + count * 80 <= size, "truncated section table")
        for i in range(count):
            at = pos + 72 + 80 * i
            name, owner, addr, n, start = struct.unpack_from("<16s16sQQI", data, at)
            name = name.rstrip(b"\0")
            if name not in ({b"__got"} if segment == b"__DATA_CONST" else {b"__text", b"__cstring", b"__stubs"}):
                continue
            require(owner == seg and name not in sections and n > 0 and
                    0 <= addr - vm == start - fo and start + n <= fo + file_size and
                    addr + n <= vm + length, "invalid " + name.decode())
            sections[name] = (addr, n, start, *struct.unpack_from("<II", data, at + 68))
    require(len(sections) == 4, "missing text, strings, GOT or import stubs")
    return base, sections


def one_command(commands, code, minimum):
    found = [(pos, size) for cmd, pos, size in commands if cmd == code]
    require(len(found) == 1 and found[0][1] >= minimum, f"invalid load command {code:#x}")
    return found[0][0]


def chained_names(data, commands, got):
    # Swift imports can be LOCAL|ABS in both indirect symbol tables. Resolve
    # the actual ADRP/LDR/BR target through the chained bind in __got.
    base, size = struct.unpack_from("<II", data, one_command(commands, 0x80000034, 16) + 8)
    require(size >= 28 and base + size <= len(data), "invalid chained fixups")
    version, starts, imports, names, count, fmt, sf = struct.unpack_from("<7I", data, base)
    require((version, fmt, sf) == (0, 1, 0) and 28 <= starts <= imports - 4
            and imports + count * 4 <= names < size, "unsupported chained imports")
    n, = struct.unpack_from("<I", data, base + starts)
    require(0 < n <= (imports - starts - 4) // 4, "invalid chain starts")
    offsets = struct.unpack_from(f"<{n}I", data, base + starts + 4)
    require(any(offsets) and all(starts + k + 8 <= imports and
            struct.unpack_from("<H", data, base + starts + k + 6)[0] == 6 for k in offsets if k),
            "expected DYLD_CHAINED_PTR_64_OFFSET")
    vm, length, fo, _, _ = got

    def resolve(pc, pos):
        hi, lo, branch = struct.unpack_from("<III", data, pos)
        require(hi & 0x9f00001f == 0x90000010 and lo & 0xffc003ff == 0xf9400210
                and branch == 0xd61f0200, "unexpected import stub")
        pages = signed((hi >> 5 & 0x7ffff) * 4 + (hi >> 29 & 3), 21)
        slot = (pc & ~4095) + 4096 * pages + (lo >> 10 & 4095) * 8 - vm
        require(0 <= slot <= length - 8 and not slot % 8, "invalid GOT slot")
        raw, = struct.unpack_from("<Q", data, fo + slot)
        index = raw & 0xffffff
        require(raw >> 63 and index < count, "invalid chained ordinal")
        record, = struct.unpack_from("<I", data, base + imports + index * 4)
        begin = base + names + (record >> 9)
        end = data.find(b"\0", begin, base + size)
        require(end > begin, "invalid chained import name")
        return data[begin:end]

    return resolve


def call_targets(data, commands, stubs, got):
    bound_name = chained_names(data, commands, got)
    sym, count, strings, length = struct.unpack_from("<4I", data, one_command(commands, 2, 24) + 8)
    indirect, n = struct.unpack_from("<II", data, one_command(commands, 11, 80) + 56)
    addr, size, start, first, stride = stubs
    require(sym + count * 16 <= len(data) and strings + length <= len(data) and
            indirect + 4 * n <= len(data) and stride == 12 and
            size % stride == 0 and first + size // stride <= n, "invalid import tables")
    result = {}
    for j in range(size // stride):
        pc = addr + j * stride
        bound = bound_name(pc, start + j * stride)
        if bound in IMPORTS:
            result[pc] = bound
        index, = struct.unpack_from("<I", data, indirect + 4 * (first + j))
        if index & 0xc0000000:  # local/absolute stub
            require(bound not in C_IMPORTS, "missing indirect C import")
            continue
        require(index < count, "invalid indirect symbol index")
        offset, kind = struct.unpack_from("<IB", data, sym + 16 * index)
        require(offset < length, "invalid symbol name")
        end = data.find(b"\0", strings + offset, strings + length)
        require(end >= 0, "unterminated symbol name")
        name = data[strings + offset:end]
        if name in IMPORTS or bound in IMPORTS:
            require(kind == 1 and name == bound, "inconsistent indirect import")
    # The Swift availability check calls a local implementation.
    rows = memoryview(data)[sym:sym + 16 * count]
    for offset, kind, value in struct.iter_unpack("<IB3xQ", rows):
        if kind & 0x0e == 0x0e and offset + len(VERSION) < length and data.startswith(VERSION + b"\0", strings + offset):
            require(value and value not in result, "invalid availability symbol")
            result[value] = VERSION
    require(set(result.values()) == IMPORTS | {VERSION}, "missing loader targets")
    return result


def function_starts(data, commands, base):
    offset, size = struct.unpack_from("<II", data, one_command(commands, 0x26, 16) + 8)
    require(offset + size <= len(data), "function starts out of range")
    result = []
    step = shift = 0
    for byte in data[offset:offset + size]:
        step |= (byte & 127) << shift
        if byte & 128:
            shift += 7
            require(shift < 64, "invalid function offset")
        elif not step:
            return result
        else:
            base += step
            result.append(base)
            step = shift = 0
    require(False, "unterminated function starts")


def arguments(words, start, call, on_path=None):
    # Recover nearby literal arguments. ARM64 ADR(P), ADD/SUB, MOVZ/K and
    # Swift's tagged immortal string address. Clear caller-saved registers on BL.
    regs = {}
    for j in range(max(0, call - 24), call):
        if on_path is not None and not on_path(j, call):
            continue
        w = words[j]
        dst, src = w & 31, w >> 5 & 31
        if w & 0xfc000000 == 0x94000000 or w & 0xfffffc1f == 0xd63f0000:
            regs = {r: v for r, v in regs.items() if r >= 19}
        elif w & 0x1f000000 == 0x10000000:
            pc = start + 4 * j
            delta = signed((w >> 5 & 0x7ffff) * 4 + (w >> 29 & 3), 21)
            regs[dst] = ((pc & ~4095) + 4096 * delta) if w >> 31 else pc + delta
        elif w & 0xbfc00000 == 0x91000000 and src in regs:
            regs[dst] = regs[src] + (-1 if w & 0x40000000 else 1) * (w >> 10 & 4095)
        elif w & 0xfffffc00 == 0xb2410000 and src in regs:
            regs[dst] = regs[src] | 1 << 63
        elif w & 0x7f800000 == 0x52800000:
            regs[dst] = (w >> 5 & 65535) << (16 * (w >> 21 & 3))
        elif w & 0x7f800000 == 0x72800000 and dst in regs:
            shift = 16 * (w >> 21 & 3)
            regs[dst] = (regs[dst] & ~(65535 << shift)) | (w >> 5 & 65535) << shift
        else:
            regs.pop(dst, None)
    return regs


def check_resources(words, calls, branches, entry, picker, closes):
    # Follow the successful Speech branch up to each cleanup. Track aliases
    # through register moves, invalidating volatile registers at each call.
    # Deliberately fail closed on spills or control flow we do not recognize.
    pending = [(entry, {0: "speech"}, "before")]
    visited = set()
    cleaned = set()
    outcomes = set()
    while pending:
        i, regs, state = pending.pop()
        key = (i, frozenset(regs.items()), state)
        if key in visited:
            continue
        visited.add(key)
        require(0 <= i < len(words) and len(visited) <= 8 * len(words), "invalid loader flow")
        w = words[i]
        dst = w & 31
        if i in branches:
            edges = branches[i]
            require(edges and all(j > i for j in edges), "unexpected exit before Speech cleanup")
            if state == "pending":
                require(w & 0xfe000000 == 0xb4000000 and regs.get(dst) == "picker",
                        "missing picker handle guard")
                good, bad = edges
                if w & 0x01000000:  # CBNZ
                    good, bad = bad, good
                pending.extend(((good, regs.copy(), "success"), (bad, regs, "failure")))
            else:
                pending.extend((j, regs.copy(), state) for j in edges)
            continue
        if i in calls or w & 0xfffffc1f == 0xd63f0000:  # BL or BLR
            name = calls.get(i)
            if name == b"_dlclose":
                require(regs.get(0) == "speech", "dlclose must receive the Speech handle")
                require(state in {"before", "success", "logged"}, "missing picker result handling")
                cleaned.add(i)
                outcomes.add(state)
                continue
            saved = {r: v for r, v in regs.items() if 19 <= r <= 28}
            if name == b"_dlsym":
                require(regs.get(0) == "speech", "unexpected Speech handle setup")
            elif name == APPEND:
                # Swift returns the new URL indirectly in storage passed in x8.
                storage = regs.get(8)
                require(isinstance(storage, int) and storage in saved.values(), "missing URL storage")
                saved = {r: "url" if v == storage else v for r, v in saved.items()}
            elif name == PATH:
                require(regs.get(20) == "url", "unexpected URL.path receiver")
                saved.update({0: "path", 1: "path object"})
            elif name == UTF8:
                require(regs.get(0) == "path" and regs.get(1) == "path object", "unexpected UTF8 source")
                saved[0] = "array"
            elif i == picker:
                require(regs.get(0) == "cstring", "unexpected picker path")
                saved[0] = "picker"
                state = "pending"
            elif name == LOG:
                require(state == "failure", "unexpected picker failure branch")
                state = "logged"
            regs = saved
        elif w & 0xffe0ffe0 == 0xaa0003e0:  # MOV Xd, Xm
            src = w >> 16 & 31
            regs[dst] = regs.setdefault(src, i)
        elif w & 0xfffffc00 == 0x91008000 and regs.get(w >> 5 & 31) == "array":
            regs[dst] = "cstring"  # Swift ContiguousArray data at +32
        else:
            regs.pop(dst, None)
            if w & 0x3a000000 == 0x28000000:  # pair load/store
                regs.pop(w >> 10 & 31, None)
        pending.append((i + 1, regs, state))
    require(cleaned == set(closes) and {"success", "logged"} <= outcomes, "missing Speech cleanup")


def check_body(words, start, targets, strings):
    calls = {}
    branches = {}
    for i, w in enumerate(words):
        if w >> 26 == 0x25:  # BL
            target = start + 4 * (i + signed(w & 0x3ffffff, 26))
            calls[i] = targets.get(target)
        elif w >> 26 == 5:  # B
            branches[i] = [i + signed(w & 0x3ffffff, 26)]
        elif w & 0x7e000000 in (0x34000000, 0x36000000) or w & 0xff000010 == 0x54000000:
            bits = 14 if w & 0x7e000000 == 0x36000000 else 19
            branches[i] = [i + 1, i + signed(w >> 5 & ((1 << bits) - 1), bits)]
        elif w & 0xfffffc1f in (0xd65f0000, 0xd61f0000) or w & 0xffe0001f == 0xd4200000:
            branches[i] = []

    def reachable(entry, skip=None):
        todo, seen = [entry], set()
        while todo:
            i = todo.pop()
            if 0 <= i < len(words) and i != skip and i not in seen:
                seen.add(i)
                todo.extend(branches.get(i, [i + 1]))
        return seen

    live = reachable(0)

    def dominates(i, j):
        return i in live and j in live and j not in reachable(0, i)

    def args_for(i):
        return arguments(words, start, i, dominates)

    sites = {name: [i for i in calls if calls[i] == name and i in live] for name in IMPORTS | {VERSION}}
    require(len(sites[b"_dlopen"]) == len(sites[IMP]) == len(sites[b"_NSSelectorFromString"]) == 2
            and all(len(sites[n]) == 1 for n in (VERSION, b"_dlsym", APPEND, PATH, UTF8, LOG)),
            "missing guarded calls")
    version, lookup = sites[VERSION][0], sites[b"_dlsym"][0]
    speech, picker = sites[b"_dlopen"]
    first, second = sites[IMP]
    closes = set(sites[b"_dlclose"])
    require(closes and all(not (reachable(i + 1) & closes) for i in closes), "missing or repeated cleanup")
    for gate, next_call in ((version, speech), (speech, lookup), (lookup, first), (first, second), (second, picker)):
        # Clang/Swift tests the returned optional or availability bool in w0/x0.
        test = gate + 1
        guard = 0x34000000 if gate == version else 0xb4000000
        require(test in branches and words[test] & 0xfe00001f == guard,
                "missing zero-result guard")
        good, bad = branches[test]
        if words[test] & 0x01000000:  # CBNZ
            good, bad = bad, good
        require(dominates(gate, next_call) and dominates(test, next_call) and next_call in reachable(good)
                and next_call not in reachable(bad), "incorrect failure branch")
        if gate == speech:
            require(not (reachable(bad) & closes) and all(dominates(test, i) for i in closes),
                    "cleanup without a Speech handle")
            check_resources(words, calls, branches, good, picker, closes)

    args = args_for(version)
    require([args.get(i) for i in range(4)] == [2, 26, 0, 0], "wrong iOS availability threshold")
    args = args_for(speech)
    require(args.get(1) == 17 and strings.get(args.get(0)) == SPEECH, "wrong Speech load")
    require(strings.get(args_for(lookup).get(1)) == ANALYZER, "wrong dlsym literal")
    require(args_for(picker).get(1) == 6, "wrong picker load mode")
    append, path, utf8 = (sites[n][0] for n in (APPEND, PATH, UTF8))
    require(dominates(second, append) and dominates(append, path) and dominates(path, utf8)
            and dominates(utf8, picker), "missing path construction")
    for call, literal in ((append, PICKER), (sites[LOG][0], FAILURE)):
        args = args_for(call)
        require(args.get(0) == (0xd000000000000000 | len(literal))
                and strings.get((args.get(1, 0) ^ (1 << 63)) + 32) == literal,
                "wrong URL filename or failure log argument")


def check_loader(data, commands):
    base, sections = section_map(data, commands)
    targets = call_targets(data, commands, sections[b"__stubs"], sections[b"__got"])
    start, size, pos, _, _ = sections[b"__text"]
    require(sys.byteorder == "little" and size % 4 == 0, "expected little-endian arm64 text")
    words = memoryview(data)[pos:pos + size].cast("I")
    vm, n, fo, _, _ = sections[b"__cstring"]
    literals = {}
    for value in (SPEECH, ANALYZER, PICKER, FAILURE):
        i = data.find(value + b"\0", fo, fo + n)
        while i >= 0:
            if i == fo or data[i-1] == 0:
                literals[vm + i - fo] = value
            i = data.find(value + b"\0", i + 1, fo + n)
    require(set(literals.values()) == {SPEECH, ANALYZER, PICKER, FAILURE}, "missing standalone C strings")
    starts = function_starts(data, commands, base)
    starts.append(start + size)
    require(starts[0] == start and all(start <= pc < start + size and pc % 4 == 0 for pc in starts[:-1]),
            "invalid function boundaries")
    # Scan only direct BLs to dlsym. Inspect the containing function, not arbitrary
    # nearby bytes or a weak Swift symbol in __LINKEDIT.
    lookups = {pc for pc in targets if targets[pc] == b"_dlsym"}
    owners = []
    for i, w in enumerate(words):
        if w >> 26 == 0x25 and start + 4 * (i + signed(w & 0x3ffffff, 26)) in lookups:
            pc = start + i * 4
            idx = bisect_right(starts, pc) - 1
            lo, hi = starts[idx], starts[idx + 1]
            body = words[(lo - start) // 4:(hi - start) // 4]
            if literals.get(arguments(body, lo, (pc - lo) // 4).get(1)) == ANALYZER:
                owners.append((body, lo))
    require(len(owners) == 1, "expected one analyzer lookup")
    check_body(*owners[0], targets, literals)
