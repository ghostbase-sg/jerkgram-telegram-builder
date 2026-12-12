"""Verify the exact lookup location used by getAppBundle().url in RAW and packaged IPA."""
from pathlib import PurePosixPath
import struct
import sys
import zipfile


def check_bundle(path):
    with zipfile.ZipFile(path) as archive:
        paths = [PurePosixPath(p) for p in archive.namelist()]
        apps = [p.parent for p in paths if len(p.parts) == 3 and p.parts[0] == 'Payload'
                and p.parent.suffix == '.app' and p.name == 'Info.plist']
        images = [p for p in paths if p.name == 'SGSnowflake.png']
        if len(apps) != 1 or images != [apps[0] / 'SGSnowflake.png']:
            raise ValueError(f'Unexpected Winter bundle paths: {images}')
        # Apple may optimize the source PNG (e.g. CgBI before IHDR).
        with archive.open(str(images[0])) as f:
            if f.read(8) != b'\x89PNG\r\n\x1a\n':
                raise ValueError('Invalid PNG')
            for _ in range(2):
                size, kind = struct.unpack('>I4s', f.read(8))
                if kind == b'IHDR' and size == 13 and struct.unpack('>II', f.read(8)) == (128, 128):
                    return
                if kind != b'CgBI' or size > 256:
                    break
                f.read(size + 4)
            raise ValueError('Unexpected Winter PNG header')


if __name__ == '__main__':
    check_bundle(sys.argv[1])
    print('PASS Winter PNG path and dimensions')
