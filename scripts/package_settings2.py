"""Use the existing verified packager and RAW recovery for the new candidate."""
import sys
from pathlib import Path
from package_jg13 import main, preserve_raw_ipa, ROOT
from settings2_release import configuration


if __name__ == '__main__':
    config = configuration()
    if len(sys.argv) == 3 and sys.argv[1] == '--preserve-only':
        source = Path(sys.argv[2])
        if source.is_file():
            out = ROOT / 'artifacts'
            out.mkdir(exist_ok=True)
            name = f'Jerkgram-{config["product_version"]}-Build{config["build_number"]}-{config["artifact_suffix"]}'
            preserve_raw_ipa(source, out, name, config)
    else:
        main(config=config)
