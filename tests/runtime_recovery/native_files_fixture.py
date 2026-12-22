"""Non-runnable loader metadata for Files tests. No executable segments or linked code."""
import struct

from jerkgram_finalize_build126_keychain_package1 import dylib_command
from native_files import LOADER_MARKERS
from native_files_loader import SPEECH, PICKER, ANALYZER, VERSION, IMP, APPEND, PATH, UTF8, LOG, FAILURE

IOS = struct.pack("<6I", 0x32, 24, 2, 15 << 16, 0, 0)
LINK = dylib_command(SPEECH.decode())


def ui_fixture(fault=None, shift=0):
    # Synthetic addresses are unrelated to any product. No executable segments.
    base = 0x100000000 + shift
    txt, cstr, stubs, metadata = 0x800 + shift, 0x1000 + shift, 0x1800 + shift, 0x2000 + shift
    markers = tuple(b"_" + m if m == ANALYZER and fault == "weak" else m for m in LOADER_MARKERS)
    literals = b"\0".join((*markers, SPEECH, b""))
    ids = [b"_dlopen", b"_dlsym", b"_dlclose", IMP, b"_NSSelectorFromString",
           APPEND, PATH, UTF8, LOG, b"_swift_release"]
    version = txt + 0x400
    calls = {name: stubs + 12 * i for i, name in enumerate(ids)}
    calls[VERSION] = version

    # Exercise the small set of instruction encodings consumed by the validator.
    words = []
    failure, cleanup, end = 52, 62, 66

    def call(name):
        delta = (calls[name] - txt) // 4 - len(words)
        words.append(0x94000000 | delta)

    def test(name, destination=end):
        call(name)
        branch = 0x34000000 if name == VERSION else 0xb4000000
        if name == b"_dlopen" and fault == "truncated speech guard":
            branch = 0x34000000
        words.append(branch | (int(fault == name) << 24) | ((destination - len(words)) << 5))

    def move(dst, src):
        words.append(0xaa0003e0 | src << 16 | dst)

    def jump(destination):
        words.append(0x14000000 | (destination - len(words)))

    def literal(reg, value):
        delta = cstr + literals.index(value) - txt - len(words) * 4
        words.append(0x10000000 | (delta & 3) << 29 | (delta >> 2) << 5 | reg)

    def immediate(reg, value):
        words.append(0x52800000 | (value << 5) | reg)

    for i, value in enumerate((2, 25 if fault == "version" else 26, 0, 0)):
        immediate(i, value)
    test(VERSION)
    literal(0, SPEECH)
    immediate(1, 1 if fault == "speech flags" else 17)
    test(b"_dlopen")
    move(23, 0)
    if fault == "handle":
        immediate(0, 0)
    literal(1, PICKER if fault == "lookup argument" else ANALYZER)
    test(b"_dlsym", cleanup)
    for _ in range(2):
        call(b"_NSSelectorFromString")
    test(IMP, cleanup)
    test(IMP, cleanup)
    literal(8, ANALYZER if fault == "filename" else PICKER)
    # Swift immortal String of length 19, indirect URL result in x8.
    words.extend((0xd1008108, 0xb2410101, 0xd2800260, 0xf2fa0000))
    move(8, 22)
    call(b"_swift_release" if fault == "wrong append" else APPEND)
    move(20, 21 if fault == "wrong receiver" else 22)
    call(PATH)
    if fault == "wrong path":
        immediate(0, 0)
    call(UTF8)
    move(20, 0)
    words.append(0x91008280 if fault != "wrong cstring" else 0x9100a280)
    immediate(1, 2 if fault == "picker flags" else 6)
    call(b"_dlopen")
    if fault == "immediate close":
        call(b"_dlclose")
    move(22, 0)
    move(0, 20)
    call(b"_swift_release")
    if fault != "missing guard":
        branch = 0xb5000000 if fault == "inverted guard" else 0xb4000000
        words.append(branch | (failure - len(words)) << 5 | (23 if fault == "wrong guard" else 22))
    if fault == "overwrite speech":
        move(23, 22)
    move(0, 22 if fault == "close picker" else 23)
    call(b"_dlclose")
    jump(cleanup if fault == "double close" else end)
    assert len(words) <= failure
    words.extend([0] * (failure - len(words)))
    literal(8, ANALYZER if fault == "wrong log" else FAILURE)
    words.extend((0xd1008108, 0xb2410101, 0xd2800000 | len(FAILURE) << 5, 0xf2fa0000))
    call(LOG)
    jump(end if fault == "missing failure cleanup" else cleanup)
    words.extend([0] * (cleanup - len(words)))
    move(0, 22 if fault == "bad failure cleanup" else 23)
    call(b"_dlclose")
    jump(end)
    words += [0] * (end - len(words)) + [0xd65f03c0]
    code = struct.pack(f"<{len(words)}I", *words)

    symbols = b"\0".join((b"", *ids, VERSION, b""))
    entries = b"".join(struct.pack("<IBBHQ", symbols.index(n), 1, 0, 0, 0) for n in ids)
    entries += struct.pack("<IBBHQ", symbols.index(VERSION), 14, 1, 0, base + version)
    indices = list(range(len(ids)))
    for name in (APPEND, PATH, UTF8, LOG):
        indices[ids.index(name)] = 0xc0000000
    if fault == "wrong import":
        indices[1] = 2
    table = struct.pack(f"<{len(ids)}I", *indices)
    starts = bytes((0x80 | (txt & 127), txt >> 7, 0))
    section_data = [(b"__text", txt, len(code)), (b"__cstring", cstr, len(literals)), (b"__stubs", stubs, 12 * len(ids))]
    sections = b"".join(struct.pack("<16s16sQQ8I", name, b"__TEXT", base + pos, size, pos,
                                    0, 0, 0, 0, 0, 12 if name == b"__stubs" else 0, 0)
                        for name, pos, size in section_data)
    segment = struct.pack("<II16s4Q4I", 0x19, 72 + len(sections), b"__TEXT", base, metadata, 0,
                          metadata, 0, 0, len(section_data), 0) + sections
    # __got and chained bind descriptors, including LOCAL|ABS Swift entries.
    got = bytearray()
    trampolines = bytearray()
    for index, name in enumerate(ids):
        slot = base + metadata + len(got)
        delta = (slot >> 12) - ((base + stubs + len(trampolines)) >> 12)
        trampolines += struct.pack("<3I", 0x90000010 | (delta & 3) << 29 | (delta >> 2) << 5,
                                   0xf9400210 | ((slot & 4095) // 8) << 10, 0xd61f0200)
        target = ids.index(b"_swift_release") if name == APPEND and fault == "bad chained import" else index
        got += struct.pack("<Q", (1 << 63) | (2 << 51 if index + 1 < len(ids) else 0) | target)
    got_section = struct.pack("<16s16sQQ8I", b"__got", b"__DATA_CONST", base + metadata, len(got), metadata,
                              0, 0, 0, 0, 0, 0, 0)
    data_const = struct.pack("<II16s4Q4I", 0x19, 152, b"__DATA_CONST", base + metadata, len(got), metadata,
                             len(got), 0, 0, 1, 0) + got_section
    chain = struct.pack("<III", 2, 0, 12) + struct.pack("<IHHQIHH", 24, 16384, 6, metadata, 0, 1, 0)
    imports = b"".join(struct.pack("<I", (symbols.index(name) << 9) | 1) for name in ids)
    begin = 28 + len(chain)
    fixups = struct.pack("<7I", 0, 28, begin, begin + len(imports), len(ids), 1, 0) + chain + imports + symbols
    dyld = struct.pack("<4I", 0x80000034, 16, metadata + len(got), len(fixups))
    offset = metadata + len(got) + len(fixups)
    indirect = offset + len(entries) + len(symbols)
    sym = struct.pack("<6I", 2, 24, offset, len(ids) + 1, offset + len(entries), len(symbols))
    dyn = struct.pack("<II48xII16x", 11, 80, indirect, len(ids))
    functions = struct.pack("<4I", 0x26, 16, indirect + len(table), len(starts))
    commands = [IOS, segment, data_const, sym, dyn, functions, dyld]
    if fault != "no Speech":
        commands.append(LINK)
    header = struct.pack("<8I", 0xfeedfacf, 0x100000c, 0, 6, len(commands), sum(map(len, commands)), 0, 0)
    data = (header + b"".join(commands)).ljust(txt, b"\0") + code
    data = data.ljust(cstr, b"\0") + literals
    data = data.ljust(stubs, b"\0") + trampolines
    return data.ljust(metadata, b"\0") + got + fixups + entries + symbols + table + starts
