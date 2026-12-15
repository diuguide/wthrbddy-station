"""Release bundles must deploy independently and exclude local credentials."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def test_bundle_is_complete_reproducible_and_contains_only_release_files(self):
        revision = 'a' * 40
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp)
            command = [sys.executable, str(ROOT / 'tools/package_firmware.py'),
                       '--revision', revision, '--output', str(destination)]
            subprocess.run(command, check=True, capture_output=True)
            archive = next(destination.glob('*.zip'))
            first = archive.read_bytes()
            with ZipFile(archive) as bundle:
                manifest = json.loads(bundle.read('manifest.json'))
                firmware = {'config.py', 'button.py', 'conn.py', 'new_1.py',
                            'temp_1.py', 'weather_sensor.py', 'si7021.py', 'hdc1080.py',
                            'weather_display.py', 'ssd1306.py', 'main.py'}
                self.assertEqual(set(manifest['firmware']), firmware)
                self.assertEqual(manifest['revision'], revision)
                self.assertEqual(set(bundle.namelist()), firmware | {
                    'tools/deploy.py', 'README.md', 'LICENSE', 'SSD1306_LICENSE.txt',
                    'manifest.json', 'REVISION', 'SHA256SUMS'})
                for line in bundle.read('SHA256SUMS').decode().splitlines():
                    expected, name = line.split('  ', 1)
                    self.assertEqual(hashlib.sha256(bundle.read(name)).hexdigest(), expected)
                # The bundled uploader must work after extraction without the repository.
                extracted = destination / 'extracted'
                bundle.extractall(extracted)
                subprocess.run([sys.executable, str(extracted / 'tools/deploy.py'), '--help'],
                               cwd=temp, check=True, capture_output=True)
            expected = archive.with_suffix('.zip.sha256').read_text().split()[0]
            self.assertEqual(hashlib.sha256(first).hexdigest(), expected)
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual(archive.read_bytes(), first)

    def test_invalid_revision_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run([
                sys.executable, str(ROOT / 'tools/package_firmware.py'),
                '--revision', '../../bad', '--output', temp,
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(list(Path(temp).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
