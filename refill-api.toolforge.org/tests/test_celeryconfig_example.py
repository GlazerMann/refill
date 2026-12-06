import runpy
import unittest

from ._celery_helpers import SOURCE_DIR


class TestExampleCeleryConfig(unittest.TestCase):
    def test_local_configuration_uses_local_redis(self):
        config = runpy.run_path(str(SOURCE_DIR / "celeryconfig.example.py"))
        self.assertEqual(config["broker_url"], "redis://localhost")
        self.assertEqual(config["result_backend"], config["broker_url"])
        self.assertIn("refill.tasks", config["imports"])
        self.assertEqual(config["task_annotations"]["*"]["rate_limit"], "5/s")
