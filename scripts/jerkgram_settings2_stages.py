"""Exact successors of the delivered Build184 Analytics/Observer source.

Restore boundaries in reverse order: later stages intentionally change earlier
owners. Historical native suites are not replayed at each boundary.
"""
import argparse
from contextlib import ExitStack, contextmanager
from pathlib import Path
import tempfile

from jg132_beta3_stages import apply_stage, manifest, parent_source_view
from jg131_final_stages import source_view

ROOT = Path(__file__).resolve().parents[1]
STAGES = (
    'settings2-storage-safety',
    'settings2-native-media-retention',
    'settings2-store-transaction',
    'settings2-archive-bounded-zip',
    'settings2-canonical-retention',
    'settings2-manual-native-cleanup',
    'jg003-warning-material',
    'jg001-selection-permissions',
    'jg002-profile-forward-anonymous',
    'settings2-storage-native-components',
    'settings2-ghost-runtime',
    'settings2-channel-links',
    'settings2-native-layout',
    'settings2-archive-logical-codec',
    'settings2-archive-expanded-flow',
    'settings2-build185-identity',
    'settings2-build186-native-rework',
    'settings2-build187-native-fixes',
    'settings2-build188-ghost-recovery',
    'settings2-build188-surface-recovery',
    'settings2-build188-preview-layout',
    'settings2-build188-analytics-delivery',
    'settings2-build188-import-lifecycle',
    'settings2-build188-context-extraction',
    'settings2-build188-compact-history',
    'settings2-build188-style-labels',
    'settings2-build188-identity',
    'settings2-build188-compact-reset',
    'settings2-build188-history-identity',
    'settings2-build188-compact-alignment',
    'settings2-build188-neighbor-labels',
    'settings2-build189-native-preview',
    'settings2-build189-core',
    'settings2-build189-storage',
    'settings2-build189-candidate',
)


@contextmanager
def predecessor_view(source):
    with ExitStack() as stack:
        view = Path(source).resolve()
        for stage in reversed(STAGES):
            view = stack.enter_context(parent_source_view(view, stage))
        yield view


def verify(source):
    from verify_jerkgram_analytics_v3 import verify as verify_analytics
    from verify_jerkgram_profile_observer_v1 import verify as verify_observer
    with predecessor_view(source) as before:
        verify_analytics(before)
        verify_observer(before)
    analytics = (Path(source) / 'submodules/TelegramUI/Sources/JerkgramAnalyticsV3.swift').read_text()
    if analytics.count('static let productionTransportEnabled = true') != 1:
        raise RuntimeError('Settings2 final Analytics v3 delivery must be enabled')
    print('Settings2 final Analytics v3 delivery ON; stored user preference remains authoritative', flush=True)
    print('Settings2 source boundaries VERIFIED; native/app/device evidence separate', flush=True)


def apply(source):
    source = Path(source).resolve()
    identity = manifest(STAGES[-1])
    name = next(iter(identity['owners']))
    from jg132_beta3_stages import digest
    if (source / name).is_file() and digest((source / name).read_bytes()) == identity['owners'][name]['after_sha256']:
        verify(source)
        return
    # Check the complete chain in owned copies before mutating any real owner.
    names = {name for stage in STAGES for name in manifest(stage)['owners']}
    replacements = {name: (source / name).read_bytes() if (source / name).is_file() else None for name in names}
    with tempfile.TemporaryDirectory(prefix='settings2-preflight-') as directory:
        trial = source_view(source, Path(directory) / 'source', replacements)
        for stage in STAGES:
            apply_stage(trial, stage)
        verify(trial)
    for stage in STAGES:
        apply_stage(source, stage)
    verify(source)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT / 'work/swiftgram-src')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    (verify if args.verify else apply)(args.source_root)
