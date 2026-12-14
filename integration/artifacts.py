"""Evidence from the execroot, including Mach-O load commands (not file names)."""
import hashlib
import json
from pathlib import Path
import re
import struct
import unicodedata


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def decode(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, ('duplicate JSON key', key))
            result[key] = value
        return result

    def invalid(value):
        raise ValueError(('invalid JSON number', value))

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def equal(left, right):
    # JSON booleans are not integer counters or process exit codes.
    return json.dumps(left,sort_keys=True,allow_nan=False) == json.dumps(right,sort_keys=True,allow_nan=False)


def load(path):
    return decode(path.read_text(encoding='utf-8'))


def relative(path):
    return (isinstance(path, str) and path and not path.startswith(('/', '-', '@')) and
            not any(c in path for c in '\0\n\r\\') and str(Path(path)) == path and '..' not in Path(path).parts)


def regular(root, name):
    require(relative(name), ('unsafe artifact path', name))
    # bazel-out itself is the workspace convenience link. Refuse aliases below it.
    base = root/'bazel-out' if name.startswith('bazel-out/') else root
    path = root/name
    require(path.is_file() and path.resolve() == base.resolve()/path.relative_to(base), ('missing or aliased file', name))
    return path


def checksum(path):
    with path.open('rb') as stream:
        return hash_stream(stream)


def hash_stream(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(block)
    return digest.hexdigest()


def check_overlay(text, protected):
    """Only the explicit, fall-through JSON subset of LLVM VFS v0 is admissible."""
    data = decode(text)
    require(isinstance(data, dict) and set(data) <= {'version', 'roots', 'case-sensitive', 'use-external-names',
            'overlay-relative', 'fallthrough'} and type(data.get('version')) is int and data['version'] == 0
            and isinstance(data.get('roots'), list) and data.get('fallthrough', True) is True
            and all(type(v) is bool for k,v in data.items() if k not in ('version', 'roots')),
            'unsupported VFS overlay')
    # Bazel's execution root and the checkout are different absolute paths.
    # Compare components, including the case-insensitive macOS spelling.
    def parts(path):
        return tuple(unicodedata.normalize('NFD', p).casefold() for p in Path(path).parts if p != '/')

    prefixes, names = set(), set()
    for path in protected:
        value = parts(path)
        names.add(value[-1])
        prefixes.update(value[:n] for n in range(1, len(value) + 1))
    seen = set()

    def walk(entry, parent=(), depth=0):
        require(depth < 32 and isinstance(entry, dict), 'invalid VFS entry')
        name = entry.get('name')
        require(isinstance(name, str) and name and not any(c in name for c in '\0\n\r\\')
                and '..' not in Path(name).parts and (not depth or not name.startswith('/')),
                ('ambiguous VFS path', name))
        path = parent + parts(name)
        kind = entry.get('type')
        if kind == 'directory':
            require(set(entry) == {'type', 'name', 'contents'} and isinstance(entry['contents'], list),
                    'invalid VFS directory')
            for item in entry['contents']:
                walk(item, path, depth + 1)
        else:
            # A directory remap can capture an entire unknown execroot.
            # Header maps can expose a reviewed header under a shorter alias.
            require(kind == 'file' and set(entry) == {'type','name','external-contents'}
                    and isinstance(entry['external-contents'], str) and entry['external-contents']
                    and path and path not in seen, 'invalid VFS mapping')
            seen.add(path)
            require(path[-1] not in names and not any(path[n:] in prefixes for n in range(len(path))), ('VFS hides compiler input', name))
    for root in data['roots']:
        walk(root)


def deployment(triple):
    match = re.fullmatch(r'arm64-apple-(ios|macosx?)(\d+)\.(\d+)(?:\.(\d+))?(-simulator)?', triple)
    require(match and not (match[1] != 'ios' and match[5]) and int(match[2]) < 65536
            and int(match[3]) < 256 and int(match[4] or 0) < 256, ('invalid triple', triple))
    return (int(match[2]) << 16) | (int(match[3]) << 8) | int(match[4] or 0)


def object_info(root, name, declared, triple):
    """Check a thin little-endian 64-bit ARM relocatable and the entire file digest."""
    require(name.startswith('bazel-out/') and name.endswith('.o'), ('unexpected object', name))
    path = regular(root, name)
    size = path.stat().st_size
    require(type(declared.get('size')) is int and size == declared['size'] and size >= 32,
            ('object length', name))
    with path.open('rb') as stream:
        header = stream.read(32)
        magic, cpu, subtype, kind, count, length, _, reserved = struct.unpack('<8I', header)
        require((magic, cpu, subtype, kind, reserved) == (0xfeedfacf, 0x0100000c, 0, 1, 0)
                and 0 < 8 * count <= length <= min(size - 32, 16 * 1024**2), ('invalid ARM64 MH_OBJECT', name))
        commands = stream.read(length)
        require(len(commands) == length, 'truncated load commands')
        offset = 0
        version = None
        text = symbols = False
        for _ in range(count):
            require(offset + 8 <= length, 'truncated load command')
            cmd, n = struct.unpack_from('<II', commands, offset)
            require(8 <= n <= length - offset and not n % 8, ('invalid command size', name))
            if cmd == 0x32:  # LC_BUILD_VERSION
                require(version is None and n >= 24, ('ambiguous platform', name))
                platform, minimum, sdk, tools = struct.unpack_from('<4I', commands, offset+8)
                require(n == 24 + 8 * tools, 'invalid build version')
                version = dict(platform=platform, minimum=minimum, sdk=sdk)
            elif cmd == 0x19:  # LC_SEGMENT_64
                require(n >= 72, 'truncated segment')
                start, span, _, _, sections = struct.unpack_from('<QQIII', commands, offset+40)
                require(n == 72 + 80 * sections and 32 + length <= start <= start + span <= size,
                        'invalid segment')
                for i in range(sections):
                    at = offset + 72 + 80*i
                    section, segment, _, extent, pos, _, reloc, nrel, flags = struct.unpack_from('<16s16sQQ5I', commands, at)
                    if flags & 0xff not in (1, 12, 18):  # zero-fill sections occupy no bytes
                        require(start <= pos <= pos + extent <= start + span, 'invalid section range')
                    require(reloc + 8 * nrel <= size, 'invalid relocation range')
                    if (section.rstrip(b'\0'), segment.rstrip(b'\0')) == (b'__text', b'__TEXT'):
                        require(not text and flags & 0xff == 0, 'ambiguous text section')
                        text = True
            elif cmd == 2:  # LC_SYMTAB
                require(n == 24 and not symbols, 'invalid symbol table')
                pos, total, strings, strlen = struct.unpack_from('<4I', commands, offset+8)
                require(32 + length <= pos <= pos + 16 * total <= strings <= strings + strlen <= size,
                        'invalid symbol or string range')
                symbols = True
            elif cmd == 0x2d:  # LC_LINKER_OPTION (Swift autolinks)
                require(n >= 16, 'truncated linker options')
                strings = commands[offset+12:offset+n].rstrip(b'\0')
                require(strings and len(strings.split(b'\0')) == struct.unpack_from('<I', commands, offset+8)[0],
                        'invalid linker options')
            else:
                # Reject legacy version commands, mixed minimums and unknown layouts.
                require(cmd in (0xb, 0x29, 0x2e) and n == {0xb:80, 0x29:16, 0x2e:16}[cmd],
                        ('unsupported object command', name, cmd))
            offset += n
        require(offset == length and version and text and symbols, ('incomplete Mach-O', name))
        minimum = deployment(triple)
        platform = 1 if '-macos' in triple else 7 if triple.endswith('-simulator') else 2
        require(version['platform'] == platform and version['minimum'] == minimum, ('object target mismatch', name))
        stream.seek(0)
        require(hash_stream(stream) == declared.get('sha256'), ('object digest mismatch', name))
    return version


def _words(value):
    """Clang Makefile tokens. Refuse commands, variables and ambiguous escapes."""
    words, token = [], []
    i = 0
    while i < len(value):
        c = value[i]
        i += 1
        if c in ' \t':
            if token:
                words.append(''.join(token))
                token.clear()
        elif c in '\\$':
            require(i < len(value) and (value[i] in ' #' if c == '\\' else value[i] == '$'),
                    'unsupported dependency escape')
            token.append(value[i])
            i += 1
        else:
            require(c not in ':#;|%*?[]' and ord(c) >= 32, 'ambiguous dependency syntax')
            token.append(c)
    if token:
        words.append(''.join(token))
    return words


# Xcode 27.1 records this implicit SDK input before the translation unit
# for device builds. Do not ignore arbitrary prefixes or basename matches.
SDK_METADATA = ('/Applications/Xcode_27.1.app/Contents/Developer/Platforms/'
                'iPhoneOS.platform/Developer/SDKs/iPhoneOS27.1.sdk/SDKSettings.json')


def compiler_dependencies(root, request, output, source, obj, headers, *, disk_hit=False):
    """The .d must be an output of the same spawn as the object.

    Clang records actual preprocessing inputs. Do not infer them from search
    roots or Bazel's (potentially much larger) set of declared inputs.
    """
    require(request and output.keys() == {request['path']}, 'missing or extra dependency output')
    name = request['path']
    info = output[name]
    location = {}
    if disk_hit and not (root/name).exists() and not (root/name).is_symlink():
        # Bazel's Apple C++ action may consume a .d for input discovery
        # without staging it in bazel-out even with --remote_download_regex.
        # The same action must identify the exact bytes in the verified CAS.
        key = info['sha256']
        require(re.fullmatch('[a-f0-9]{64}', key) and relative(name)
                and name.startswith('bazel-out/') and name.endswith('.d'), 'invalid dependency key')
        location['cas'] = f'seed/cas/{key[:2]}/{key}'
        path = regular(root.parent, location['cas'])
    else:
        path = regular(root, name)
    require(0 < info['size'] == path.stat().st_size <= 16 * 1024**2, 'dependency length')
    data = path.read_bytes()
    require(len(data) == info['size'] and hashlib.sha256(data).hexdigest() == info['sha256'], 'dependency digest')
    text = data.decode('utf-8').replace('\r\n', '\n')
    require(text.endswith('\n') and not re.search(r'(?<![ \t])\\\n|\\\n(?![ \t])', text),
            'invalid dependency continuation')
    lines = text.replace('\\\n', ' ').split('\n')
    primary = lines[0]
    target, separator, dependencies = primary.partition(':')
    require(separator and _words(target) == [obj], 'dependency target differs from object')
    files = _words(dependencies)
    require(len(files) == len(set(files)), 'duplicate dependency')
    if files[:1] == [SDK_METADATA]:
        files = files[1:]
    require(files and files[0] == source, 'wrong dependency source')
    # Some drivers emit -MP phony rules, never an additional dependency list.
    phony = set()
    for line in lines[1:]:
        if not line:
            continue
        key = _words(line.removesuffix(':'))
        require(line.endswith(':') and len(key) == 1 and key[0] in files[1:] and key[0] not in phony,
                'unexpected extra dependency rule')
        phony.add(key[0])
    for expected in headers:
        matches = [file for file in files[1:] if Path(file).name.casefold() == Path(expected).name.casefold()]
        require(matches == [expected], ('header missing or shadowed in compiler dependencies', expected))
    return dict(**request, **info, **location, source=source, object=obj, headers=sorted(headers))
