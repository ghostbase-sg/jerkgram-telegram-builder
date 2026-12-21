#!/usr/bin/env python3
"""Check an untouched RAW or a packaged Winter candidate. No runtime claim."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from native_files import verify_ipa


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ipa")
    parser.add_argument("--raw", action="store_true", help="Before packaging, require a clean RAW")
    args = parser.parse_args()
    verify_ipa(args.ipa, raw=args.raw)
    print("PASS: 13 executable bundles, iOS 15 minimum, guarded Files loader and",
          "clean RAW" if args.raw else "one pinned main-app FilePickerFix")
