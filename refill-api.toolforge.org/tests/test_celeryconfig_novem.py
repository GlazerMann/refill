import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SOURCE_DIR = Path(__file__).resolve().parents[1] / 'www' / 'python' / 'src'


class TestNovemCeleryConfig(unittest.TestCase):
    def run_config(self, password, module='celeryconfig_novem', tool_name=None):
        env = os.environ.copy()
        env.pop('REDIS_PASSWORD', None)
        env.pop('REFILL_TOOL_NAME', None)
        if password is not None:
            env['REDIS_PASSWORD'] = password
        if tool_name is not None:
            env['REFILL_TOOL_NAME'] = tool_name
        env['CELERY_CONFIG_MODULE'] = module
        env['PYTHONPATH'] = str(SOURCE_DIR)
        env['PYWIKIBOT_NO_USER_CONFIG'] = '2'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        with tempfile.TemporaryDirectory() as workdir:
            return subprocess.run(
                [
                    sys.executable,
                    '-c',
                    'import json; from refill.tasks import app; '
                    'print(json.dumps([app.conf.broker_url, '
                    'app.conf.result_backend, app.conf.task_default_queue]))',
                ],
                cwd=workdir,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
            )

    def test_isolated_config_is_loaded_by_task_app(self):
        result = self.run_config('test:@/% password')
        self.assertEqual(result.returncode, 0, result.stderr)
        url = 'redis://:test%3A%40%2F%25%20password@redis:6379/0'
        self.assertEqual(json.loads(result.stdout), [url, url, 'refill-novem-test'])

    def test_missing_password_fails(self):
        result = self.run_config(None)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('REDIS_PASSWORD is required', result.stderr)

    def test_toolforge_config_uses_the_selected_tool_queue(self):
        for tool_name in ('novem-test', 'refill-api'):
            with self.subTest(tool_name=tool_name):
                result = self.run_config('test:@/% password', 'celeryconfig_toolforge', tool_name)
                self.assertEqual(result.returncode, 0, result.stderr)
                url = 'redis://:test%3A%40%2F%25%20password@redis:6379/0'
                self.assertEqual(json.loads(result.stdout), [url, url, 'refill-' + tool_name])

    def test_toolforge_config_requires_the_tool_name(self):
        result = self.run_config('password', 'celeryconfig_toolforge')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('REFILL_TOOL_NAME is required', result.stderr)


if __name__ == '__main__':
    unittest.main()
