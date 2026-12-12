"""Verify the compiled Swiftgram image in the actual main app catalog on macOS."""
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import zipfile


def catalog_info(data):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'Assets.car'
        path.write_bytes(data)
        tool = [shutil.which("assetutil")] if shutil.which("assetutil") else ["xcrun", "assetutil"]
        return json.loads(subprocess.check_output([*tool, "--info", str(path)]))


def check_bundle(path):
    with zipfile.ZipFile(path) as archive:
        paths = [PurePosixPath(p) for p in archive.namelist()]
        apps = [p.parent for p in paths if len(p.parts) == 3 and p.parts[0] == 'Payload'
                and p.parent.suffix == '.app' and p.name == 'Info.plist']
        if len(apps) != 1 or any(p.name == 'SGSnowflake.png' for p in paths):
            raise ValueError('Unexpected app topology or loose Winter PNG')
        catalog = apps[0] / 'Assets.car'
        if paths.count(catalog) != 1:
            raise ValueError('Expected one main asset catalog')
        rows = catalog_info(archive.read(str(catalog)))
        if not any(row.get('Name') == 'SGSnowflake' and row.get('Scale') == 3
                   and row.get('PixelWidth') == 128 and row.get('PixelHeight') == 128 for row in rows):
            raise ValueError('SGSnowflake 128x128 @3x missing from the app catalog')


if __name__ == '__main__':
    check_bundle(sys.argv[1])
    print('PASS Winter app catalog SGSnowflake 128×128 @3x')
