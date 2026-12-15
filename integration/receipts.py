"""Evidence shared by the Apple runner, Linux XCTest and failure witnesses."""
from collections import Counter
import re
import xml.etree.ElementTree as ET


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


APPLE = re.compile(r"""Test Case ['"]-\[(\w+(?:\.\w+)+) (test\w+)\]['"] (started|passed|failed|skipped)(.*)""")
LINUX = re.compile(r"Test Case '(\w+)\.(test\w+)' (started|passed|failed|skipped)(.*)")
START = re.compile(r"(?:\.| at \d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+)")
END = re.compile(r"(?:\.| \(\d+(?:\.\d+)? seconds?\)\.?)")


SUITE = re.compile(r"""Test Suite (['"])([^'"]+)\1 (started|passed)(?:\.| at \d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?\.?)?""")
SUMMARY = re.compile(
    r"Executed (\d+) tests?, (?:with )?(?:0 tests? skipped and )?0 failures? \(0 unexpected\)"
    r"(?: in \d+(?:\.\d+)?(?: \(\d+(?:\.\d+)?\))? seconds?)?\.?"
)
ANSI = re.compile(r"\x1b\[[\d;]*m")


def events(text, expected, *, apple=False, module=None, reference=None):
    """The main log needs all events. An auxiliary stream may contain just totals."""
    require(expected and all(re.fullmatch(r'\w+\.test\w+', n) and v in ('passed', 'failed')
                             for n, v in expected.items()), 'invalid expected cases')
    pattern = APPLE if apple else LINUX
    active, completed = set(), set()
    order = []
    positive = 'failed' not in expected.values()
    stack = []
    ended = set()
    pending_count = None
    closed = standalone_count = False
    classes = Counter(case.split('.')[0] for case in expected)
    lines = ANSI.sub('', text).splitlines()
    has_events = any(re.search(r'\bTest\s+Case\b', line) for line in lines)
    for raw in lines:
        line = raw.strip()
        if positive:
            require(not re.search(r'(?:^|:)\s*(?:fatal )?error:|(?:\*\* )?(?:TEST(?: EXECUTE)?|BUILD) '
                                  r'(?:FAILED|CANCELLED|INTERRUPTED)\b|^Testing failed:|-- Test timed out at '
                                  r'|xcodebuild (?:stuck on simulator|command got stuck|command can not launch test)', line),
                    ('unsuccessful test run', line))
            if re.search(r'\bTest\s+Suite\b', line):
                match = SUITE.fullmatch(line)
                require(match and not closed and not standalone_count, ('invalid or unsuccessful suite', line))
                name, state = match[2], match[3]
                outer = name in ('All tests', 'Selected tests')
                require(name not in ended and pending_count is None, ('duplicate or incomplete suite', name))
                if state == 'started':
                    require(not outer or (not stack and not active and not completed), 'late suite start')
                    stack.append((name, len(completed)))
                else:
                    require(not active, 'suite ended with active cases')
                    if stack:
                        opened, offset = stack.pop()
                        require(name == opened, ('unmatched suite end', name))
                    else:
                        offset = 0
                    ended.add(name)
                    if outer:
                        require(not stack and (not has_events or len(completed) == len(expected)), 'premature suite end')
                        closed = True
                    count = classes[name.split('.')[-1]]
                    require(outer or name.endswith('.xctest') or count, ('unrecognized suite', name))
                    if count and '.' in name and module:
                        require(name.rsplit('.',1)[0] == module, 'wrong suite module')
                    pending_count = count or len(expected)
                    if has_events:
                        require(len(completed) - offset == pending_count, ('suite event count', name))
                continue
            if re.search(r'\bExecuted\s+\S+\s+tests?\b', line):
                summary = SUMMARY.fullmatch(line)
                require(not standalone_count and summary and int(summary[1]) == (pending_count or len(expected)) and
                        (not has_events or len(completed) >= int(summary[1])) and
                        (not closed or pending_count is not None), ('inconsistent suite count', line))
                standalone_count = pending_count is None
                pending_count = None
                continue
        if not re.search(r'\bTest\s+Case\b', line):
            continue
        require(not closed and not standalone_count and pending_count is None, 'case after suite end')
        match = pattern.fullmatch(line)
        require(match, ('unrecognized XCTest event', line))
        cls, method, event, tail = match.groups()
        if apple:
            require(line[len('Test Case ')] == line[line.index(']')+1], 'mismatched event quotes')
        if stack and stack[-1][0].split('.')[-1] in classes:
            require(cls.split('.')[-1] == stack[-1][0].split('.')[-1], 'case in another suite')
        require((START if event == 'started' else END).fullmatch(tail), ('ambiguous outcome', line))
        name = cls + '.' + method
        order.append((name, event))
        if event == 'started':
            require(name not in active and name not in completed, ('repeated start', name))
            active.add(name)
        else:
            require(name in active, ('outcome without start', name))
            active.remove(name)
            short = name.rsplit('.', 2)[-2] + '.' + method
            require(expected.get(short) == event, ('unexpected outcome', name, event))
            completed.add(name)
    require(not stack and pending_count is None and not active, ('unfinished suite or cases', sorted(active)))
    if reference is not None and not has_events:
        return []
    suffixes = Counter('.'.join(case.split('.')[-2:]) for case in completed)
    require(suffixes == Counter(expected.keys()), ('missing or duplicate cases', set(expected) ^ suffixes.keys()))
    if apple:
        modules = {case.rsplit('.', 2)[0] for case in completed}
        require(len(modules) == 1 and (module is None or modules == {module}), ('wrong test module', modules, module))
    require(reference is None or order == reference, 'embedded events disagree with main log')
    return order


def check_state(node):
    # Positive allowlists. A contradiction in any representation wins.
    for attr, value in node.attrib.items():
        key = attr.lower()
        require(key == attr and not (node.tag == 'testcase' and key in ('tests', 'testcasecount')),
                ('ambiguous XML attribute', attr))
        if key in ('status', 'result', 'outcome', 'state'):
            allowed = {'passed', 'success', 'completed'}
            if key == 'status':
                allowed.add('run')
            require(value.lower() in allowed, ('nonpassing XML status', key, value))
        elif key in ('failures', 'failure', 'failed', 'error', 'errors', 'skipped', 'skip', 'disabled',
                     'ignored', 'notrun', 'pending', 'incomplete', 'cancelled', 'aborted', 'unexpected'):
            require(value.lower() in ('0', 'false'), ('negative XML evidence', key, value))
        elif key in ('success', 'passed', 'executed', 'run'):
            require(value.lower() in ('true', '1'), ('negative XML evidence', key, value))
        else:
            require(key in ('name', 'classname', 'class', 'tests', 'id', 'file', 'line', 'package',
                            'time', 'duration', 'timestamp', 'hostname', 'assertions', 'testcasecount'),
                    ('unsupported XML attribute', key))


def xml_cases(root, order, wrapper, *, swift_suite=None):
    expected = {name for name, state in order if state == 'passed'}
    registry = {'.'.join(case.split('.')[-2:]): 'passed' for case in expected}

    def output(child):
        require(not list(child) and not child.attrib, 'non-text system output')
        events(child.text or '', registry, apple=True, module=order[0][0].rsplit('.',2)[0], reference=order)

    require(root.tag in ('testsuite', 'testsuites'), 'not a test suite')
    suites = []
    cases = []

    def walk(node, depth):
        require(depth <= 32, 'deep XML')
        check_state(node)
        suites.append(node)
        require(not (node.text or '').strip(), 'unexpected XML text')
        prior = len(cases)
        for child in node:
            require(not (child.tail or '').strip(), 'unexpected XML tail')
            if child.tag in ('testsuite', 'testsuites'):
                walk(child, depth + 1)
            elif child.tag == 'testcase':
                require(node.tag == 'testsuite', 'orphan case')
                check_state(child)
                require(not (child.text or '').strip(), 'unsupported case content')
                for stream in child:
                    require(stream.tag in ('system-out', 'system-err') and not (stream.tail or '').strip(),
                            'nonpassing or ambiguous case content')
                    output(stream)
                cases.append(child)
            elif child.tag in ('system-out', 'system-err'):
                output(child)
            elif child.tag == 'properties':
                require(not child.attrib and not (child.text or '').strip() and all(
                    prop.tag == 'property' and set(prop.attrib) == {'name','value'} and not list(prop)
                    and not (prop.text or '').strip() and not (prop.tail or '').strip() for prop in child),
                    'invalid XML properties')
            else:
                raise ValueError(('unsupported XML evidence', child.tag))
        count = len(cases) - prior
        require(count > 0, 'empty suite')
        for attr in ('tests', 'testcasecount'):
            require(node.get(attr, str(count)) == str(count), ('wrong test count', node.attrib, count))

    walk(root, 0)
    if wrapper and len(cases) == 1 and cases[0].get('name') == wrapper:
        # bazel 9.2 tools/test/generate-xml.sh, one unsharded test binary.
        suite = suites[-1]
        case = cases[0]
        require(root.tag == 'testsuites' and len(suites) == 2 and suite.get('name') == wrapper
                and suite.get('tests') == '1' and suite.get('failures') == suite.get('errors') == '0'
                and case.get('status') == 'run' and not case.get('classname') and not case.get('class')
                and case.get('time') == case.get('duration') and re.fullmatch(r'\d+(\.\d+)?', case.get('time', '')),
                'unrecognized Bazel wrapper')
        return
    # The pinned rules_swift XUnitTestRecorder serializes a dictionary tree.
    # XCTest log order remains mandatory. Dictionary iteration is unordered.
    if swift_suite and any('classname' not in case.attrib for case in cases):
        module, name = swift_suite
        require(root.tag == 'testsuites' and not root.attrib and len(root) == 1 and
                len(suites) == 2 and root[0].tag == 'testsuite' and
                root[0].attrib == dict(name=name, status='run', result='completed') and
                list(root[0]) == cases, 'ambiguous swift_test class')
        observed = Counter()
        for case in cases:
            method = case.get('name','')
            require(set(case.attrib) == {'status','result','name','time'} and not len(case)
                    and case.get('status') == 'run' and case.get('result') == 'completed'
                    and re.fullmatch(r'\d+\.\d{3}',case.get('time',''))
                    and re.fullmatch(r'test\w+',method), 'invalid swift_test method')
            observed[module+'.'+name+'.'+method] += 1
        require(observed == Counter(expected), 'swift_test disagrees with XCTest log')
        return
    named = Counter()
    for case in cases:
        cls = case.get('classname', '')
        method = case.get('name', '').removesuffix('()')
        require(re.fullmatch(r'\w+(?:\.\w+)+', cls) and case.get('class', cls) == cls and
                re.fullmatch(r'test\w+', method), ('incomplete XML identification', cls, method))
        named[cls + '.' + method] += 1
    require(named == Counter(expected), 'XML disagrees with XCTest log')


def harness_stream(raw, root, native):
    """Demultiplex observed stdout layouts of the hosted Postbox fixture.

    Separate only complete diagnostics with a matching original XML copy.
    Never reconstruct a name or status. A split numeric duration additionally
    needs agreement with both representations in the native xcresult tree.
    """
    diagnostic = 'SQL error 1: no such table: t19 on SQL'
    lines = raw.split('\n')
    separated = []
    for i, line in enumerate(lines):
        if not line or line == diagnostic:
            continue
        if diagnostic in line:
            before, _, after = line.partition(diagnostic)
            if before.startswith('Test Case '):
                # The full case name and status have to be intact before
                # the inserted diagnostic. The line break of the diagnostic
                # must still be present immediately after the event.
                whole = APPLE.fullmatch(before+after)
                require(whole and whole[3]=='passed' and i+2<len(lines) and lines[i+1]==''
                        and re.search(r' passed \([0-9]+\.[0-9]{0,2}$',before)
                        and re.fullmatch(r'[0-9]{1,3} seconds\)\.',after),'split case or outcome')
                time = re.fullmatch(r' \(([0-9]+\.[0-9]{3}) seconds\)\.',whole[4])
                key = whole[1].split('.')[-1]+'.'+whole[2]
                node = native.get(key,{})
                seconds = node.get('durationInSeconds')
                require(time and type(seconds) in (float,int) and seconds>=0
                        and node.get('duration')==time[1]+'s' and format(seconds,'.3f')==time[1],
                        'unconfirmed native duration')
                lines[i] = before+after
                separated.append(i)
                continue
            # The entire message may arrive inside an outer suite title.
            if before.startswith("Test Suite '") and "'" not in before[12:] and after:
                suite = SUITE.fullmatch(before+after)
                require(suite and suite[2] in ('Selected tests','All tests'), 'ambiguous outer suite')
                lines[i] = before+after
                separated.append(i)
            continue
        if not line.startswith('S'):
            continue
        # A complete event was emitted between the prefix and suffix of
        # one SQL message. Require both pieces, including their whitespace.
        for token in ('Test Case ', 'Test Suite '):
            prefix, sep, body = line.partition(token)
            if not sep or not diagnostic.startswith(prefix):
                continue
            event = sep+body
            require(i+1 < len(lines) and lines[i+1] and prefix+lines[i+1]==diagnostic
                    and (APPLE.fullmatch(event) or SUITE.fullmatch(event)), 'ambiguous hosted streams')
            lines[i],lines[i+1] = event,''
            separated.append(i)
            break
    if not separated:
        return raw
    prefix = '\nGenerated test.log (if the file is not UTF-8, then this may be unreadable):\n'
    streams = list(root.iter('system-out'))
    require(len(streams)==1 and streams[0].text==prefix+raw+'      '
            and not list(root.iter('system-err')) and raw.count('** TEST EXECUTE SUCCEEDED **')==1,
            'different or incomplete hosted logs')
    print('Hosted SQL interleaving at raw log lines', [n+1 for n in separated], flush=True)
    parsed = '\n'.join(lines)
    streams[0].text = prefix+parsed+'      '
    return parsed


def apple(group, log, xml, required, *, module=None, wrapper=None, swift_suite=None, report=None):
    require(required and len(set(required)) == len(required) and log.is_file() and xml.is_file(),
            ('missing test evidence or duplicate registry', group))
    raw = log.read_text()
    data = xml.read_text()
    require('<!DOCTYPE' not in data and '<!ENTITY' not in data, 'unexpected XML declarations')
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError(('malformed XML', group)) from error
    if report is not None:
        native = hosted(report,required)
        if (group in ('HarnessAccountContextTests','HarnessExternalSetUndoTests')
                and wrapper=='Tests/ComposerHarness/HarnessChecks'
                and module=='Tests_ComposerHarness_ComposerHarnessTestsLib'):
            raw = harness_stream(raw,root,native)
    completed = events(raw, dict.fromkeys(required, 'passed'), apple=True, module=module)
    xml_cases(root, completed, wrapper, swift_suite=swift_suite)
    return sorted(required)


def hosted(report, expected):
    """Match the native xcresult tree in addition to the test log and Bazel XML."""
    found = {}

    def visit(node, suite=None):
        require(isinstance(node,dict) and node.get('result','Passed')=='Passed', 'unsuccessful xcresult node')
        kind = node['nodeType']
        if kind=='Test Suite':
            suite = node['name'].split('.')[-1]
        if kind=='Test Case':
            name = node['name'].removesuffix('()')
            ident = node.get('nodeIdentifier','').removesuffix('()')
            parts = ident.split('/')
            require(len(parts)>=2 and parts[-1]==name and node.get('result')=='Passed',
                    'missing XCTest identity or outcome')
            cls = parts[-2].split('.')[-1]
            method = cls+'.'+name
            require((not suite or cls==suite) and method in expected and method not in found,
                    ('wrong or duplicate xcresult method',method))
            found[method] = node
        for child in node.get('children',[]):
            visit(child,suite)
    for root in report['testNodes']:
        visit(root)
    require(expected and found.keys()==set(expected), 'incomplete xcresult')
    return found


def read_hosted(folder, evidence, group, expected):
    """xcresulttool builds an index. Keep the Bazel output immutable."""
    import os
    from pathlib import Path
    import shutil
    import subprocess
    import tempfile
    import zipfile
    if __package__:
        from . import artifacts
    else:
        import artifacts
    src = folder/'test.outputs/test.xcresult'
    require(src.is_dir() and not src.is_symlink() and (src/'Info.plist').is_file(), 'missing result bundle')
    with tempfile.TemporaryDirectory() as work:
        dest = Path(work)/'test.xcresult'
        # copytree preserves read-only directory permissions even with
        # copy_function=copyfile. Create private writable directories.
        with zipfile.ZipFile(evidence/(group+'-original.zip'),'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
            for path,dirs,files in os.walk(src):
                relative = Path(path).relative_to(src)
                directory = dest/relative
                directory.mkdir()
                require(not any((Path(path)/n).is_symlink() for n in dirs), 'aliased result directory')
                for leaf in files:
                    file = Path(path)/leaf
                    require(file.is_file() and not file.is_symlink(), 'aliased result file')
                    copy = directory/leaf
                    shutil.copyfile(file,copy)
                    require(artifacts.checksum(file)==artifacts.checksum(copy), 'changed result bytes')
                    archive.write(copy,str(Path('test.xcresult')/relative/leaf))
        summary = evidence/(group+'-xcresult.json')
        with summary.open('wb') as output:
            subprocess.run(['xcrun','xcresulttool','get','test-results','tests','--path',str(dest)],
                           stdout=output,check=True,timeout=90)
        report = artifacts.load(summary)
        hosted(report,expected)
        return report
