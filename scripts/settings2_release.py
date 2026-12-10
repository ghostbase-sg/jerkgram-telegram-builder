"""Build205 candidate identity without rewriting the frozen Build184 predecessor."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def configuration():
    values = json.loads((ROOT / "jerkgram-migration.json").read_text())
    if values['build_number'] != 184 or values['upstream_new_sha'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46':
        raise RuntimeError('Settings2 predecessor changed; review the successor identity')
    return dict(values, build_number=205, product_version="1.3.1", product_display_version="1.3.1",
                product_technical_version="1.3.1", release_type="Candidate", release_identity_in_plist=True,
                native_files_candidate=True,
                upstream_new_source="Official Telegram-iOS release-13.5",
                upstream_new_sha="4334a025cfdfcbf10ed5d98d5f07914797e7c19f", upstream_new_version="13.5",
                bundle_short_version="13.5", artifact_suffix='',
                product_base_branch='dev/settings-2-13.2',
                upstream_migration_evidence={"manifest": "patches/settings2-13.5/manifest.json", "scope": "Exact source owners; Swift and runtime evidence separate"})


if __name__ == '__main__':
    print(json.dumps(configuration(), indent=2))
