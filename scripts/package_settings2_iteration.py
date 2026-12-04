"""Package an ordinal-controlled IPA with the frozen Settings 2 packager."""
import argparse
import json
import os
from pathlib import Path
import sys

from apply_jerkgram_build124_telegram_api_credentials1 import validate_credentials
from package_jg13 import ROOT, main
from settings2_apple_iteration import document_bundles
from settings2_release import configuration


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ordinal", type=int, choices=(193, 194))
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    raw_bundles = document_bundles(args.raw, args.ordinal)
    _, api_hash = validate_credentials(os.getenv("JERKGRAM_TELEGRAM_API_ID"), os.getenv("JERKGRAM_TELEGRAM_API_HASH"))
    if api_hash == "0" * 32:
        raise RuntimeError("Packaging requires the production Telegram API hash")
    config = dict(configuration(), build_number=args.ordinal)
    sys.argv = [sys.argv[0], str(args.raw)]
    main(config=config, packaged_api_hash=api_hash)
    ipa, = (ROOT / "artifacts").glob("*-TEST.ipa")
    if raw_bundles != document_bundles(ipa, args.ordinal):
        raise RuntimeError("Packaging changed the build identity of an executable bundle")
    receipt = ipa.with_suffix(".json")
    report = json.loads(receipt.read_text())
    report["verified_executable_bundle_versions"] = raw_bundles
    receipt.write_text(json.dumps(report, indent=2) + "\n")
