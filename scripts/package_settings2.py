"""Use the existing verified packager and RAW recovery for the new candidate."""
import os
import sys
from apply_jerkgram_build124_telegram_api_credentials1 import validate_credentials
from pathlib import Path
from package_jg13 import main, preserve_raw_ipa, ROOT
from settings2_release import configuration


if __name__ == '__main__':
    beta = os.getenv("JG_SETTINGS2_PACKAGE_BETA")
    config = configuration(beta=beta) if beta else configuration()
    if len(sys.argv) == 3 and sys.argv[1] == '--preserve-only':
        source = Path(sys.argv[2])
        if source.is_file():
            out = ROOT / 'artifacts'
            out.mkdir(exist_ok=True)
            name = f'Jerkgram-{config["product_version"]}-Build{config["build_number"]}-{config["artifact_suffix"]}'
            preserve_raw_ipa(source, out, name, config)
    elif len(sys.argv) == 3 and sys.argv[1] == '--packaged-api':
        _, api_hash = validate_credentials(os.getenv("JERKGRAM_TELEGRAM_API_ID"), os.getenv("JERKGRAM_TELEGRAM_API_HASH"))
        if api_hash == "0" * 32:
            raise RuntimeError("Packaging requires the production Telegram API hash")
        del sys.argv[1]
        main(config=config, packaged_api_hash=api_hash)
    else:
        main(config=config)
