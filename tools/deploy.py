#!/usr/bin/env python3
"""Upload a complete firmware set, verify it, and clear cached imports by reset."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = ('config.py', 'button.py', 'conn.py', 'new_1.py', 'temp_1.py',
         'weather_display.py', 'ssd1306.py', 'main.py')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyACM0', help='Pico USB serial port')
    parser.add_argument('--clear-wifi', action='store_true', help='Erase saved WiFi settings')
    args = parser.parse_args()
    command = [sys.executable, '-m', 'mpremote', 'connect', args.port]
    expected = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in FILES}
    verification = (
        'import hashlib,binascii,json; files=' + repr(FILES) + '; '
        "print('FILES_SHA256',json.dumps({f:binascii.hexlify(hashlib.sha256(open(f,'rb').read()).digest()).decode() for f in files}))"
    )
    try:
        result = subprocess.run(command + ['fs', 'cp', *FILES, ':/', '+', 'exec', verification],
                                cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE)
        records = [line.split('FILES_SHA256 ', 1)[1] for line in result.stdout.splitlines()
                   if line.startswith('FILES_SHA256 ')]
        if not records or json.loads(records[-1]) != expected:
            raise RuntimeError('File verification failed; upload again before restarting.')
        print('Verified all %d firmware files.' % len(FILES), flush=True)
        if args.clear_wifi:
            # Clear the current module cache before using the newly uploaded code.
            cleanup = "import sys; sys.modules.pop('conn',None); sys.modules.pop('config',None); from conn import remove_wifi_credentials; remove_wifi_credentials()"
            subprocess.run(command + ['exec', cleanup], check=True)
            print('Saved WiFi settings cleared.', flush=True)
        subprocess.run(command + ['reset'], check=True)
        print('Pico restarted. Saved WiFi settings %s.' % ('cleared' if args.clear_wifi else 'preserved'))
    except (subprocess.CalledProcessError, RuntimeError, ValueError) as error:
        parser.exit(1, 'Deployment failed: %s\nClose serial monitors, check USB, and retry the same command.\n' % error)


if __name__ == '__main__':
    main()
