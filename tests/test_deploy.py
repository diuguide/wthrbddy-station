"""Deployment must verify the complete set before clearing settings or resetting."""

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from test_weather_display import ROOT, load_module


class DeployTests(unittest.TestCase):
    def run_deploy(self, clear=False, valid=True, station_id=None):
        module=load_module('deploy_test','tools/deploy.py')
        def execute(command, **kwargs):
            if 'fs' not in command:
                return subprocess.CompletedProcess(command, 0)
            stage = Path(kwargs['cwd'])
            self.uploaded = {name: (stage/name).read_bytes() for name in module.FILES}
            hashes={name:hashlib.sha256(data).hexdigest() for name,data in self.uploaded.items()}
            if not valid:
                hashes['main.py']='wrong'
            return subprocess.CompletedProcess(command,0,'FILES_SHA256 '+json.dumps(hashes)+'\n')
        args=['deploy.py','--port','TESTPORT']+(['--clear-wifi'] if clear else [])
        if station_id is not None:
            args += ['--station-id', str(station_id)]
        with patch.object(sys,'argv',args),patch('builtins.print'),patch('sys.stderr',new_callable=io.StringIO),patch.object(module.subprocess,'run',side_effect=execute) as run:
            if valid:
                module.main()
            else:
                with self.assertRaises(SystemExit) as error:
                    module.main()
                self.assertEqual(error.exception.code,1)
        return run

    def test_default_preserves_credentials_and_restarts_after_verification(self):
        run=self.run_deploy()
        self.assertEqual(run.call_count,2)
        self.assertEqual(run.call_args_list[-1].args[0][-1],'reset')
        self.assertIn('button.py',run.call_args_list[0].args[0])

    def test_clear_credentials_requires_explicit_flag(self):
        run=self.run_deploy(clear=True)
        self.assertEqual(run.call_count,3)
        self.assertIn('remove_wifi_credentials()',run.call_args_list[1].args[0][-1])
        self.assertEqual(run.call_args_list[-1].args[0][-1],'reset')

    def test_mismatched_upload_does_not_clear_or_restart(self):
        run=self.run_deploy(clear=True,valid=False)
        self.assertEqual(run.call_count,1)

    def test_device_specific_config_is_verified_without_changing_checkout(self):
        original = (ROOT/'config.py').read_bytes()
        for station_id in (1, 2, 3, 4):
            with self.subTest(station_id=station_id):
                run = self.run_deploy(station_id=station_id)
                settings = {}
                exec(self.uploaded['config.py'], settings)
                self.assertEqual(settings['STATION_ID'], station_id)
                self.assertEqual(settings['SENSOR_TYPE'], 'auto_i2c' if station_id in (3,4) else 'dht22')
                self.assertEqual(settings['BUTTON_PIN'], 14 if station_id == 4 else 17)
                self.assertEqual((ROOT/'config.py').read_bytes(), original)
                self.assertIn('si7021.py', self.uploaded)
                self.assertIn('hdc1080.py', self.uploaded)
                self.assertIn('weather_sensor.py', self.uploaded)
                self.assertEqual(run.call_args_list[-1].args[0][-1], 'reset')


if __name__ == '__main__':
    unittest.main()
