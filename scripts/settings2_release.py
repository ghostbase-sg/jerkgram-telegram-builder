"""New candidate identity without rewriting the frozen Build184 predecessor."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def configuration():
    values = json.loads((ROOT / 'jerkgram-migration.json').read_text())
    if values['build_number'] != 184 or values['upstream_new_sha'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46':
        raise RuntimeError('Settings2 predecessor changed; review the successor identity')
    return dict(values, build_number=188, product_display_version="1.2.1 Candidate", artifact_suffix='TEST',
                product_base_branch='dev/settings-2-13.2')


if __name__ == '__main__':
    print(json.dumps(configuration(), indent=2))
