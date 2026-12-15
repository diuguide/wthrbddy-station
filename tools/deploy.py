#!/usr/bin/env python3
"""Upload a complete firmware set, verify it, and clear cached imports by reset."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ('config.py', 'button.py', 'conn.py', 'new_1.py', 'temp_1.py',
         'weather_sensor.py', 'si7021.py', 'hdc1080.py', 'weather_display.py', 'ssd1306.py', 'main.py')


def stage_firmware(destination, station_id=None):
    """Prepare a device-specific copy without changing the checkout's defaults."""
    for name in FILES:
        shutil.copyfile(ROOT / name, destination / name)
    if station_id is not None:
        path = destination / 'config.py'
        config, count = re.subn(r'^STATION_ID = \d+$', 'STATION_ID = %d' % station_id,
                                path.read_text(), flags=re.MULTILINE)
        if count != 1:
            raise ValueError('Expected one STATION_ID setting in config.py')
        path.write_text(config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyACM0', help='Pico USB serial port')
    parser.add_argument('--station-id', type=int, choices=(1, 2, 3, 4),
                        help='Station number: 1/2 use DHT22; 3/4 detect Si7021/HDC1080. Defaults to config.py.')
    parser.add_argument('--clear-wifi', action='store_true', help='Erase saved WiFi settings')
    args = parser.parse_args()
    command = [sys.executable, '-m', 'mpremote', 'connect', args.port]
    verification = (
        'import hashlib,binascii,json; files=' + repr(FILES) + '; '
        "print('FILES_SHA256',json.dumps({f:binascii.hexlify(hashlib.sha256(open(f,'rb').read()).digest()).decode() for f in files}))"
    )
    try:
        with tempfile.TemporaryDirectory(prefix='wthrbddy-deploy-') as directory:
            stage = Path(directory)
            stage_firmware(stage, args.station_id)
            expected = {name: hashlib.sha256((stage / name).read_bytes()).hexdigest() for name in FILES}
            result = subprocess.run(command + ['fs', 'cp', *FILES, ':/', '+', 'exec', verification],
                                    cwd=stage, check=True, text=True, stdout=subprocess.PIPE)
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
    except (subprocess.CalledProcessError, RuntimeError, ValueError, OSError) as error:
        parser.exit(1, 'Deployment failed: %s\nClose serial monitors, check USB, and retry the same command.\n' % error)


if __name__ == '__main__':
    main()
