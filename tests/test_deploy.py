"""Deployment must verify the complete set before clearing settings or resetting."""

import hashlib
import io
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from test_weather_display import ROOT, load_module


class DeployTests(unittest.TestCase):
    def run_deploy(self, clear=False, valid=True):
        module=load_module('deploy_test','tools/deploy.py')
        hashes={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in module.FILES}
        if not valid:
            hashes['main.py']='wrong'
        result=subprocess.CompletedProcess([],0,'FILES_SHA256 '+json.dumps(hashes)+'\n')
        args=['deploy.py','--port','TESTPORT']+(['--clear-wifi'] if clear else [])
        with patch.object(sys,'argv',args),patch('builtins.print'),patch('sys.stderr',new_callable=io.StringIO),patch.object(module.subprocess,'run',return_value=result) as run:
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


if __name__ == '__main__':
    unittest.main()
