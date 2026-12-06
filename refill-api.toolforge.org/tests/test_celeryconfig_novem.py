import json
import unittest

if __package__:
    from ._celery_helpers import run_config
else:
    from _celery_helpers import run_config


class TestNovemCeleryConfig(unittest.TestCase):
    def test_isolated_config_is_loaded_by_task_app(self):
        result = run_config("test:@/% password", "celeryconfig_novem")
        self.assertEqual(result.returncode, 0, result.stderr)
        url = "redis://:test%3A%40%2F%25%20password@redis:6379/0"
        self.assertEqual(json.loads(result.stdout), [url, url, "refill-novem-test"])

    def test_missing_password_fails(self):
        result = run_config(None, "celeryconfig_novem")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REDIS_PASSWORD is required", result.stderr)


if __name__ == "__main__":
    unittest.main()
