"""A bounded grammar for the Swift and Objective-C compile actions we attest."""
from hashlib import sha256
from pathlib import Path
import re
import shlex


if __package__:
    from . import artifacts
else:
    import artifacts

require = artifacts.require
SWIFT_TOOLS = 'bazel-out/darwin_arm64-opt-exec/bin/external/rules_swift+/tools/'
SWIFT_WORKER = SWIFT_TOOLS + 'worker/worker'


# An unknown option may consume subsequent tokens. Never infer its arity by
# inspecting the next token or by dropping the option and keeping its operands.
COMMON_VALUES = set("""
-I -F -L -D -U -o -target --target -isysroot -isystem -iframework -iquote
-include -include-pch -resource-dir -working-directory -Xlinker -Xllvm
""".split())
SWIFT_VALUES = set("""
-Xcc -Xfrontend -sdk -module-name -module-cache-path -swift-version
-output-file-map -supplementary-output-file-map -emit-module-path
-emit-module-doc-path -emit-module-source-info-path -emit-objc-header-path
-emit-module-interface-path -emit-private-module-interface-path
-emit-package-module-interface-path -emit-abi-descriptor-path
-emit-dependencies-path -emit-reference-dependencies-path -import-objc-header
-import-underlying-module-path -serialize-diagnostics-path -index-store-path
-debug-prefix-map -coverage-prefix-map -file-prefix-map -package-name
-enable-experimental-feature -enable-upcoming-feature -num-threads -j
-driver-batch-count -driver-batch-seed -vfsoverlay -plugin-path -load-plugin-library
-load-plugin-executable -explicit-swift-module-map-file -const-gather-protocols-file
-emit-const-values-path -module-link-name -module-alias -user-module-version
-framework -weak-framework -Fsystem -target-variant -file-compilation-dir -pch-output-dir
""".split())
CLANG_VALUES = set("""
-Xclang -x -MF -MT -MQ -MJ -arch -fmodule-map-file -ivfsoverlay -isystem-after
-idirafter -imacros -iprefix -iwithprefix -iwithprefixbefore -dependency-file
-serialize-diagnostics --serialize-diagnostics -index-store-path -target-cpu -target-feature
""".split())
SWIFT_FLAGS = set("""
-c -emit-object -emit-module -emit-objc-header -emit-dependencies
-emit-reference-dependencies -emit-module-interface -emit-const-values
-parse-as-library -enable-testing -enable-batch-mode -disable-batch-mode
-enable-library-evolution -enable-objc-interop -whole-module-optimization -wmo
-incremental -no-whole-module-optimization -parse-stdlib -static
-import-underlying-module -enable-bare-slash-regex -disable-autolinking-runtime-compatibility
-enable-experimental-concise-pound-file -no-verify-emitted-module-interface
-serialize-diagnostics -warnings-as-errors -suppress-warnings -g -gnone
-gline-tables-only -v -parseable-output -driver-use-frontend-path-dispatch
-disable-bridging-pch -enable-experimental-explicit-module-build
-disable-explicit-modules -explicit-module-build -enable-experimental-cxx-interop
-enable-cross-module-optimization -cross-module-optimization -static-stdlib
-profile-generate -profile-coverage-mapping -frontend -avoid-emit-module-source-info
-color-diagnostics -index-ignore-system-modules -index-ignore-clang-modules -index-include-locals
""".split())
CLANG_FLAGS = set("""
-c -g -g0 -gline-tables-only -MD -MMD -MP -w -v -pipe -fPIC -fno-common
-fobjc-arc -fno-objc-arc -fblocks -fobjc-weak -fmodules -fcxx-modules
-fno-implicit-module-maps -fno-implicit-modules -fno-modules -fexceptions
-fno-exceptions -fobjc-exceptions -fno-objc-exceptions -fno-strict-aliasing
-fno-omit-frame-pointer -fstack-protector -fstack-protector-strong
-fcolor-diagnostics -no-canonical-prefixes -fno-canonical-system-headers
-fembed-bitcode-marker -fdebug-compilation-dir=. -fvisibility-inlines-hidden
-fno-autolink -fasm-blocks -fno-data-sections -fmodules-strict-decluse -fobjc-abi-version=2
-fobjc-legacy-dispatch -ObjC -fno-objc-infer-related-result-type -fobjc-arc-exceptions -fno-builtin
""".split())
FORWARD = {'-Xcc', '-Xfrontend', '-Xclang', '-Xlinker', '-Xllvm'}


# Only reviewed, arity-known options can cross a driver boundary. In particular
# -Xcc controls the importer, not the optimization mode of Swift itself.
CLANG_MODULE_FLAGS = {
    '-fmodule-file-home-is-cwd', '-fmodule-map-file-home-is-cwd', '-fno-modules-check-relocated',
    '-fmodules-hash-content', '-fmodules-embed-all-files',
}
FRONTEND_FLAGS = {
    '-no-clang-module-breadcrumbs', '-no-serialize-debugging-options', '-serialize-debugging-options',
    '-prefix-serialized-debugging-options', '-color-diagnostics', '-internalize-at-link',
    '-disable-building-interface', '-disable-implicit-swift-modules', '-disable-cross-import-overlay-search',
    '-checked-async-objc-bridging=on',
}
IMPORTER_FLAGS = {
    '-O0', '-Os', '-fstack-protector', '-fstack-protector-all', '-gmodules', '-fmodules',
    '-fno-implicit-module-maps', '-fno-implicit-modules', '-fmodules-strict-decluse', '-index-ignore-pcms',
}


def forwarded(channel, item, following, overlays, importer):
    if (channel, item) in (('-Xfrontend','-vfsoverlay'), ('-Xcc','-ivfsoverlay'), ('-Xclang','-ivfsoverlay')):
        overlays.append(following())
        return
    if channel == '-Xcc':
        if item == '-Xclang':
            channel, item = '-Xclang', following()
        elif item == '-working-directory':
            require(following() == '.', 'importer working directory')
            return
        elif item in ('-I', '-F', '-isystem', '-iquote', '-iframework', '-D'):
            require(not following().startswith('-'), 'invalid importer path')
            return
        elif item in IMPORTER_FLAGS or re.fullmatch(
                r'-(?:(?:I|F|iquote|isystem|iframework|fmodule-(?:map-file|file|name)=).+|W[\w=+-]+|D\w+(?:=.*)?)', item):
            require(item.partition('=')[0] != '-DJERKGRAM_PERF_AUDIT', 'importer audit configuration')
            return
    if channel == '-Xclang' and (item in CLANG_MODULE_FLAGS or re.fullmatch(r'-fmodule-(?:name|map-file)=.+', item)):
        return
    if channel == '-Xfrontend':
        if item in FRONTEND_FLAGS:
            return
        if item == '-clang-target':
            importer.append(following())
            return
        if item in ('-const-gather-protocols-file', '-disable-autolink-framework'):
            require(not following().startswith('-'), 'invalid frontend operand')
            return
    raise ValueError(('unsupported forwarded option', channel, item))


def parse(args, mnemonic, inputs, source, target=None, *, macro_outputs=()):
    swift = mnemonic == 'SwiftCompile'
    require(args and all(v and '\0' not in v and '\n' not in v for v in args), 'missing driver or invalid arguments')
    args = list(args)
    executable = args.pop(0)
    driver = Path(executable).name
    if swift and driver == 'worker':
        # rules_swift at dd10a249 uses tools/worker:worker on Xcode 27.1.
        # A basename on its own cannot identify this launcher.
        require(executable == SWIFT_WORKER and re.fullmatch('[a-f0-9]{64}',inputs.get(executable,''))
                and args[:1] == ['swiftc'], 'unexpected Swift worker')
        driver = 'swift_worker'
    if driver in (('swift_worker', 'swift_wrapper', 'xcrun') if swift else ('xcrun',)):
        require(args, 'missing wrapped driver')
        driver = Path(args.pop(0)).name
    require(driver in (('swift', 'swiftc', 'swift-frontend') if swift else
                       ('clang', 'clang++', 'wrapped_clang', 'wrapped_clang_pp')), ('driver', driver, mnemonic))

    frontend = swift and (driver == 'swift-frontend' or (args and args[0] == '-frontend'))
    require(driver != 'swift' or frontend, 'interpreter action')
    responses = {}
    total = 0

    def read(name, stack):
        nonlocal total
        require(name.startswith('bazel-out/') and str(Path(name)) == name and '..' not in Path(name).parts
                and name in inputs and len(stack) < 8 and name not in stack, ('response', name))
        path = artifacts.regular(source, name)
        require(path.is_file() and path.stat().st_size <= 16 * 1024**2 - total, ('unavailable response', name))
        data = path.read_bytes()
        total += len(data)
        require(data and total <= 16 * 1024**2 and b'\0' not in data and
                sha256(data).hexdigest() == inputs[name], ('response digest', name))
        responses[name] = inputs[name]
        return data.decode()

    def expand(values, stack=()):
        for value in values:
            if value.startswith('@'):
                name = value[1:]
                text = read(name, stack)
                # Materialized Bazel params use simple one-token lines or
                # shell quoting. Refuse ambiguous escape and continuation forms.
                require('\\' not in text, ('unsupported escaping', name))
                if executable == SWIFT_WORKER:
                    # The pinned rules_swift worker reads one argument per
                    # line. A space in a Swift path is part of the argument.
                    require(not any(c in text for c in ('"', "'", '\r', '\t')),
                            ('unsupported worker response quoting', name))
                    tokens = text.removesuffix('\n').split('\n')
                    require(all(t and t.strip()==t for t in tokens), 'malformed worker line')
                else:
                    tokens = shlex.split(text)
                yield from expand(tokens, (*stack, name))
            else:
                require(value and '\0' not in value and '\n' not in value, 'empty argument')
                yield value

    arity_one = COMMON_VALUES | (SWIFT_VALUES if swift else CLANG_VALUES)
    flags = SWIFT_FLAGS if swift else CLANG_FLAGS
    arguments = iter(expand(args))
    sources, primary, triples, optimizations, modules = [], [], [], [], []
    overlays, importer, outputs, maps, labels = [], [], [], [], []
    testing = compile_action = wmo = False
    macro_directory = None
    depfiles, depflags, deptargets = [], [], []
    conditions = set()

    def define(name):
        # Swift conditional compilation identifiers are not Clang macros.
        if swift:
            require(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', name), ('invalid Swift condition', name))
        if name.partition('=')[0] in ('DEBUG', 'JERKGRAM_PERF_AUDIT'):
            conditions.add(name.partition('=')[0])

    language = None
    positional = False

    def operand(option):
        value = next(arguments, None)
        require(value is not None, ('missing operand', option))
        return value

    def add(path, primary_file=False):
        require(path.endswith('.swift' if swift else ('.m', '.c')) and artifacts.relative(path), ('unexpected source', path))
        sources.append(path)
        if primary_file:
            primary.append(path)

    for value in arguments:
        if positional or not value.startswith('-'):
            add(value)
        elif value == '--':
            positional = True
        elif frontend and value in ('-filelist', '-primary-filelist'):
            for path in read(operand(value), ()).splitlines():
                add(path, value == '-primary-filelist')
        elif frontend and value == '-primary-file':
            add(operand(value), True)
        elif value in arity_one:
            item = operand(value)
            if value in FORWARD:
                def following():
                    require(operand(value) == value, ('unpaired forwarded argument', value))
                    return operand(value)
                forwarded(value, item, following, overlays, importer)
                continue
            require(not item.startswith('-'), ('ambiguous operand', value, item))
            if value in ('-ivfsoverlay','-vfsoverlay'):
                overlays.append(item)
            elif value == '-o':
                outputs.append(item)
            elif value == '-MF':
                depfiles.append(item)
            elif value in ('-MT', '-MQ'):
                deptargets.append(item)
            elif value in ('-dependency-file', '-MJ', '-include', '-include-pch', '-imacros'):
                # A forced file can appear in .d independently of the
                # translation unit's own include resolution.
                raise ValueError(('unsupported dependency channel or forced input', value))
            elif value == '-output-file-map':
                maps.append(item)
            elif value == '-supplementary-output-file-map':
                raise ValueError('unreviewed supplementary outputs')
            elif value in ('-target', '--target'):
                triples.append(item)
            elif value == '-module-name':
                require(re.fullmatch(r'\w+', item), ('invalid module', item))
                modules.append(item)
            elif value == '-D':
                define(item)
            elif value == '-x':
                require(not sources and language is None and item in ('objective-c', 'c'), ('language', item))
                language = item
            elif value == '-arch':
                require(item == 'arm64', ('architecture', item))
            elif value == '-working-directory':
                require(item == '.', ('unattested working directory', item))
            elif value == '-target-variant':
                raise ValueError('ambiguous target variant')
        elif value.startswith(('--target=', '-target=')):
            triples.append(value.partition('=')[2])
        elif value in flags:
            require(value != '-frontend' or frontend, 'misplaced frontend selector')
            compile_action |= value in ('-c', '-emit-object')
            if value in ('-MD', '-MMD'):
                depflags.append(value)
            testing |= value == '-enable-testing'
            wmo |= value in ('-wmo', '-whole-module-optimization')
        elif re.fullmatch(r'-O(?:none|size|unchecked)?' if swift else r'-O(?:[0123sz]|fast)?', value):
            optimizations.append(value)
        elif re.fullmatch(r'-(?:I|L|F|D|U).+', value):
            if value.startswith('-D'):
                define(value[2:])
        elif swift and value == '-disable-sandbox':
            # Existing zero-operand rules_swift compile_config.bzl flag.
            require(executable == SWIFT_WORKER, 'unexpected worker configuration')
        elif swift and value.startswith('-Xwrapped-swift=-macro-expansion-dir='):
            # The worker sets TMPDIR for macro expansion. Require this exact
            # directory among the same action's declared directory outputs.
            path = value.split('=',2)[2]
            require(executable == SWIFT_WORKER and macro_directory is None and artifacts.relative(path)
                    and target and list(macro_outputs) == [path] and re.fullmatch(
                        r'bazel-out/[\w.-]+/bin/' + re.escape(target[2:].replace(':','/'))
                        + r'(?:__GeneratedTestDiscoveryRunner)?\.macro-expansions',path),
                    'unbound Swift macro directory')
            macro_directory = path
        elif swift and value.startswith('-Xwrapped-swift=-bazel-target-label='):
            labels.append(re.sub(r'^@{1,2}(?=//)', '', value.split('=',2)[2]))
        elif swift and re.fullmatch(r'-j\d+|-strict-concurrency=\w+|-Xwrapped-swift=-(?:debug-prefix-pwd-is-dot|'
                r'file-prefix-pwd-is-dot|coverage-prefix-pwd-is-(?:dot|canonical)|hermetic-pcm|ephemeral-module-cache)', value):
            continue
        elif not swift and re.fullmatch(
                r'-W[\w=+-]+|-(?:std|fmodules-cache-path|fmodule-name|fmodule-map-file|fmodule-file|fvisibility|'
                r'fdebug-prefix-map|ffile-prefix-map|fmacro-prefix-map|fdebug-compilation-dir|fcoverage-prefix-map|'
                r'fmessage-length|ferror-limit|fdiagnostics-show-category|fbuild-session-file)=.+', value):
            continue
        else:
            raise ValueError(('unclassified driver option', value))
    require(compile_action and len(triples) == 1 and len(modules) <= 1, 'ambiguous compile action')
    require(sources and len(sources) == len(set(sources)) and (swift or len(sources) == 1), 'ambiguous sources')
    if language:
        require(sources[0].endswith('.c' if language == 'c' else '.m'), 'wrong Clang language')
    require(len(set(optimizations)) <= 1, 'conflicting optimization flags')
    optimization = optimizations[0] if optimizations else None
    require(optimization != '-Ounchecked', 'unchecked Swift preconditions')
    optimized = optimization is not None and optimization not in ('-Onone', '-O0')
    audit = 'JERKGRAM_PERF_AUDIT' in conditions
    mode = ('opt' if optimized and not conditions and not testing else
            'dbg' if not optimized and testing and audit else
            'model' if not optimized and testing and not audit else '')
    require(not labels or target and labels == [target], 'conflicting Swift worker target')
    if importer:
        def family(value):
            return re.sub(r'\d+(?:\.\d+){0,2}', '', value.removeprefix('arm64-apple-')).replace('macosx','macos')
        require(len(importer) == 1 and re.fullmatch(r'arm64-apple-(ios|macosx?)\d+(?:\.\d+){0,2}(-simulator)?', importer[0])
                and family(importer[0]) == family(triples[0]), 'importer platform mismatch')
    selected = primary or sources
    require(len(outputs) + len(maps) <= 1, 'ambiguous object destination')
    bindings = {}
    if maps:
        mapping = artifacts.decode(read(maps[0], ()))
        require(isinstance(mapping, dict) and set(mapping) - {''} == set(sources), 'output map input mismatch')
        for path, values in mapping.items():
            require(isinstance(values, dict) and set(values) <= {
                'object','ast-dump','index-unit-output-path','const-values','dependencies','swift-dependencies',
                'diagnostics','swiftmodule','swiftdoc','swiftsourceinfo'
            } and all(artifacts.relative(v) for v in values.values()), 'unsupported output map')
            if 'object' in values:
                bindings[path] = values['object']
        require(set(bindings) == set(selected) and len(set(bindings.values())) == len(selected),
                'ambiguous output mapping')
    elif outputs:
        require(len(selected) == 1 or (swift and wmo and not primary), 'multiple sources without WMO or map')
        bindings = dict.fromkeys(selected, outputs[0])
    texts = [read(path, ()) for path in overlays]
    for text in texts:
        artifacts.check_overlay(text, set(sources) | set(responses) | {p for p in inputs if p.endswith('.h')})
    require(len(depfiles) <= 1 and len(depflags) <= 1 and len(deptargets) <= 1, 'ambiguous dependency output')
    dependency = None
    if depflags:
        require(not swift and len(depfiles) == 1 and len(outputs) == 1 and (not deptargets or deptargets == outputs),
                'unbound dependency file')
        name = depfiles[0]
        require(artifacts.relative(name) and name.startswith('bazel-out/') and name.endswith('.d')
                and name not in inputs, 'invalid dependency output')
        dependency = dict(path=name, kind=depflags[0])
    return dict(triples=triples, mode=mode, optimization=optimization, testing=testing, dependency=dependency,
                diagnostics=sorted(conditions), module=modules[0] if modules else None,
                sources=sorted(selected), responses=responses, bindings=bindings)
