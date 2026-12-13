import json
import unittest
from pathlib import Path

from packaging.requirements import Requirement


class TestRequirements(unittest.TestCase):
    def test_deployment_pins_match_lockfile(self):
        src = Path(__file__).resolve().parents[1] / "www/python/src"
        lock = json.loads((src / "Pipfile.lock").read_text(encoding="utf-8"))
        expected = []
        for name, entry in lock["default"].items():
            marker = "; " + entry["markers"] if "markers" in entry else ""
            expected.append(Requirement(name + entry["version"] + marker))

        lines = (src / "requirements.txt").read_text(encoding="utf-8").splitlines()
        actual = [
            Requirement(line)
            for line in map(str.strip, lines)
            if line and not line.startswith(("#", "-i "))
        ]
        self.assertCountEqual(actual, expected, "Regenerate with pipenv requirements")
