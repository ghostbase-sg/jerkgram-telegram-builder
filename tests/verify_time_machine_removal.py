"""Source-only regression checks for complete removal of the chat Time Machine."""
import argparse
import hashlib
import json
import pathlib
import re

parser = argparse.ArgumentParser()
parser.add_argument('--source-root', required=True, type=pathlib.Path)
parser.add_argument('--projection-manifest', required=True, type=pathlib.Path)
args = parser.parse_args()
root = args.source_root
manifest = json.loads(args.projection_manifest.read_text())
assert len(manifest['owners']) == 502
for rel, record in manifest['owners'].items():
    if rel == "submodules/BuildConfig/Sources/BuildConfig.m":
        # The exact public overlay is checked by the existing materializer preflight.
        continue
    assert hashlib.sha256((root / rel).read_bytes()).hexdigest() == record['after_sha256'], rel
search = root / 'submodules/TelegramUI/Components/Chat/ChatSearchNavigationContentNode'
assert not (search / 'Sources/JerkgramTimeMachineController.swift').exists()
assert not (root / 'submodules/JerkgramCore/Sources/JerkgramTimeMachineIndex.swift').exists()
assert re.search(r'override public var nominalHeight: CGFloat \{\s*return 60\.0\s*\}', (search / 'Sources/ChatSearchNavigationContentNode.swift').read_text())
for dep in ['//submodules/PresentationDataUtils:PresentationDataUtils', '//submodules/AlertUI:AlertUI', '//submodules/ItemListUI:ItemListUI', '//submodules/JerkgramCore:JerkgramCore']:
    assert dep not in (search / 'BUILD').read_text(), dep
pattern = re.compile(r'time.?machine|машин[ауыой]? времен|since your last visit|с прошлого посещения|visit-watermarks|JerkgramArchiveVisitRequest|JerkgramChangesSinceLastOpening|archiveInvalidationNotification', re.I)
remaining = []
for base in [root / 'submodules', root / 'Telegram']:
    for p in base.rglob('*.swift'):
        text = p.read_text(errors='replace')
        for n, line in enumerate(text.splitlines(), 1):
            if pattern.search(line): remaining.append((p.relative_to(root).as_posix(), line.strip()))
assert remaining == [('submodules/TelegramCore/Sources/JerkgramProfileObserver.swift', 'let legacy = support.appendingPathComponent("Jerkgram/ProfileTimeMachine/observer-v1.sqlite").path')], remaining
assert 'JerkgramCanonicalEventIndexRecord' in (root / 'submodules/JerkgramCore/Sources/JerkgramIndex.swift').read_text()
print('PASS: 502 projection owners, no dedicated Time Machine owners/callers/labels, native search layout restored, legacy profile migration only')
