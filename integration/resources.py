"""Trusted fixture inventory and evidence from the macOS test process."""
from collections import Counter
import hashlib
from pathlib import Path
import re
import xml.etree.ElementTree as ET

if __package__:
    from . import artifacts, receipts
else:
    import artifacts, receipts

require = artifacts.require
HERE = Path(__file__).resolve().parent
ENGINE = 'submodules/TelegramUI/Components/Chat/ChatInputDictationEngine'
CLIPS = ENGINE + '/Tests/Clips/'
HELPER = ENGINE + '/Tests/TestResources.swift'
STORE = ENGINE + '/Tests/DictationModelStoreTests.swift'
PROBE = ENGINE + '/Evidence/TestResources.swift'
LOCK = HERE/'model-resources.json'
LINKS = ['third-party/'+name+'/'+name for name in ('tinyasr','tinylid')]
DATA = ([CLIPS + name + '.wav' for name in ('ar', 'de', 'en', 'ru', 'ru-long')]
        + [LINKS[0] + '/models/' + name + '.gz' for name in
           ('en-ru-uk.tzf', 'en-es-it-pt.tzf', 'en-fa.tzf', 'en-km.tzf', 'uz.tzf', 'silero_vad.onnx')]
        + [LINKS[1] + '/tinylid.bin.gz'])


def pinned(manifest):
    lock = artifacts.load(LOCK)
    require(manifest['head'] == lock['head'] == (HERE/'source-commit.txt').read_text().strip()
            and manifest['base'] == lock['base'] and manifest['patch'] == lock['patch']
            and lock['files'].keys() == set(LINKS + DATA)
            and lock['decoded'].keys() == {p for p in DATA if p.endswith('.gz')}, 'unreviewed model snapshot')
    return lock


def instrument(text):
    for old, new in [
        ('try Gunzip.decompress(source, to: destination)',
         'try ResourceReceipt.unpack(path, source: source, destination: destination)'),
        ('return TestResources.samples(wav: data)',
         'ResourceReceipt.clip(name, data: data)\n        return TestResources.samples(wav: data)'),
    ]:
        require(text.count(old) == 1, 'changed test resource loader')
        text = text.replace(old, new)
    return text + '\n' + (HERE/'model-probe.swift.inc').read_text()


def overlay(source, lock):
    """Leave the original loader untouched. Substitute exactly one test-only source."""
    package = source/ENGINE
    for name in (HELPER, STORE, ENGINE+'/BUILD'):
        require(artifacts.checksum(artifacts.regular(source,name)) == lock['support'][name], 'model helper drift')
    content = instrument((source/HELPER).read_text())
    require(hashlib.sha256(content.encode()).hexdigest() == lock['support'][PROBE], 'model probe drift')
    build = (package/'BUILD').read_text()
    old = '        "Tests/**/*.swift",\n    ])'
    require(build.count(old) == 1, 'unknown test package')
    (source/PROBE).parent.mkdir()
    with (source/PROBE).open('x') as out:
        out.write(content)
    with (package/'BUILD.bazel').open('x') as out:
        out.write(build.replace(old, '        "Tests/**/*.swift",\n    ], exclude = ["Tests/TestResources.swift"]) + ["Evidence/TestResources.swift"]'))


# Exact clip reads in the pinned 24-method suite, including loops. The seven
# models are unzipped once per process, when the first embedded store is built.
CLIP_USES = {
    'testALongMessageUpdatesAsItGoes': ('ru-long',7),
    'testUpdatesAreThrottledByTheirInterval': ('ru-long',3),
    'testCancelStopsBetweenPieces': ('ru-long',7),
    'testArabicMessageGoesToTheServer': ('ar',1),
    'testGermanGoesToTheServer': ('de',1),
    'testEnglishIsTranscribedLocally': ('en',1),
    'testRussianIsTranscribedLocally': ('ru',1),
    'testPrepareIsAskedForEachStepInOrder': ('ru',1),
    'testPrepareFailingGoesToTheServer': ('ru',1),
    'testUnsureUsesRouteAmong': ('ru',1),
    'testNoPackGoesToTheServer': ('ru',2),
    'testOtherOnTopUnderTheBarIsUnsure': ('ru',2),
    'testIdentifierWaitTimesOut': ('ru',1),
    'testWithoutModelsItGoesToTheServer': ('ru',1),
}


def usage(log, xml, run, lock):
    """Called after the ordinary XCTest lifecycle and XML checks."""
    active, markers, opened = set(), [], Counter()
    loader = None
    uses_store = set(CLIP_USES) - {'testWithoutModelsItGoesToTheServer'}
    uses_store.update(('testNoSpeechGoesToTheServer','testShortSpeechUsesTheDefaultRoute'))
    for line in log.read_text().splitlines():
        case = receipts.APPLE.fullmatch(line.strip())
        if case:
            if case[3] == 'started':
                active.add(case[2])
                if loader is None and case[2] in uses_store:
                    loader = case[2]
            else:
                active.remove(case[2])
        if 'JG_MODEL_RESOURCE' not in line:
            continue
        parts = line.split()
        require(len(parts) == 5 and parts[:2] == ['JG_MODEL_RESOURCE', run] and len(active) == 1,
                'orphaned or ambiguous model read')
        _, _, path, digest, decoded = parts
        require(path in DATA and lock['files'][path] == digest and lock['decoded'].get(path,'-') == decoded,
                ('wrong runfile or decoded bytes', path))
        method, = active
        require(path.endswith('.wav') or method == loader, 'model unpacked outside initial store setup')
        opened[(method if path.endswith('.wav') else 'unzip',path)] += 1
        markers.append(line.strip())
    expected = Counter({(method,CLIPS+clip+'.wav'):n for method,(clip,n) in CLIP_USES.items()})
    expected.update(('unzip',path) for path in lock['decoded'])
    require(opened == expected, 'missing, repeated or unexpected model reads')
    for stream in ET.fromstring(xml.read_text()).iter():
        if stream.tag not in ('system-out','system-err'):
            continue
        copies = [line.strip() for line in (stream.text or '').splitlines() if 'JG_MODEL_RESOURCE' in line]
        require(not copies or copies == markers, 'embedded resource receipts disagree')
    return dict(sorted(Counter(line.split()[2] for line in markers).items()))
