#!/usr/bin/env python3
"""Package the deployment allowlist; never include local Wi-Fi credentials."""

import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from deploy import FILES, ROOT


def package(revision, output):
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('revision must be a full lowercase Git commit SHA')
    sources = (*FILES, 'tools/deploy.py', 'README.md', 'LICENSE', 'SSD1306_LICENSE.txt')
    payloads = {name: (ROOT / name).read_bytes() for name in sources}
    payloads['REVISION'] = (revision + '\n').encode()
    payloads['manifest.json'] = (json.dumps({
        'revision': revision,
        'micropython_version': '1.24.1',
        'board': 'Raspberry Pi Pico W',
        'firmware': {name: hashlib.sha256(payloads[name]).hexdigest() for name in FILES},
    }, indent=2, sort_keys=True) + '\n').encode()
    payloads['SHA256SUMS'] = ''.join(
        '%s  %s\n' % (hashlib.sha256(data).hexdigest(), name)
        for name, data in sorted(payloads.items())
    ).encode()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    archive = output / ('wthrbddy-station-%s.zip' % revision[:12])
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as bundle:
        for name, data in sorted(payloads.items()):
            # Fixed timestamps and permissions make a revision's ZIP reproducible.
            info = ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            bundle.writestr(info, data)
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix('.zip.sha256').write_text('%s  %s\n' % (checksum, archive.name))
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True, help='Full Git commit SHA')
    parser.add_argument('--output', default=ROOT / 'dist', type=Path)
    args = parser.parse_args()
    try:
        print(package(args.revision, args.output))
    except (OSError, ValueError) as error:
        parser.exit(1, 'Packaging failed: %s\n' % error)


if __name__ == '__main__':
    main()
