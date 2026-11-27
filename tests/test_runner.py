import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from genmon.config import config_from_dict
from genmon.graph import pillow_available
from genmon.runner import run


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.base = Path(self._temporary.name).resolve()
        self.path = self.base / "config.json"
        self.now = 1700000000

    def config(self, tests):
        return config_from_dict(
            {"tests": tests},
            path=self.path,
        )

    def test_unknown_type_is_recorded_as_down_and_does_not_stop_others(self):
        config = self.config(
            {
                "a_unknown": {"type": "no-such-test"},
                "b_load": {"type": "loadavg", "red": 4, "yellow": 2},
            }
        )
        with mock.patch(
            "genmon.tests.loadavg.os.getloadavg", return_value=(0.1, 0.2, 0.3)
        ):
            with self.assertLogs("genmon.runner", level="WARNING"):
                results = run(config, now=self.now, make_images=False)

        self.assertEqual([(r.name, r.value) for r in results], [
            ("a_unknown", 0),
            ("b_load", 1),
        ])
        self.assertEqual(
            (self.base / "data" / "a_unknown.log").read_text(),
            "%d:0\n" % self.now,
        )
        self.assertEqual(
            (self.base / "data" / "b_load.log").read_text(),
            "%d:1\n" % self.now,
        )

    def test_only_runs_and_prints_one_test(self):
        config = self.config(
            {
                "a": {"type": "loadavg", "red": 4, "yellow": 2},
                "b": {"type": "loadavg", "red": 4, "yellow": 2},
            }
        )
        output = io.StringIO()
        with mock.patch(
            "genmon.tests.loadavg.os.getloadavg", return_value=(0.1, 0.2, 0.3)
        ):
            with redirect_stdout(output):
                results = run(
                    config,
                    only="b",
                    now=self.now,
                    make_images=False,
                )

        self.assertEqual([r.name for r in results], ["b"])
        self.assertEqual(output.getvalue(), "b : 1\n")
        self.assertFalse((self.base / "data" / "a.log").exists())
        self.assertTrue((self.base / "data" / "b.log").exists())

    def test_config_error_is_recorded_as_down(self):
        config = self.config({"web": {"type": "http"}})
        with self.assertLogs("genmon.runner", level="WARNING"):
            results = run(config, now=self.now, make_images=False)
        self.assertEqual(results[0].value, 0)
        self.assertIn("url", results[0].error)

    @unittest.skipUnless(pillow_available(), "Pillow is not installed")
    def test_image_is_written(self):
        config = self.config(
            {"load": {"type": "loadavg", "red": 4, "yellow": 2}}
        )
        with mock.patch(
            "genmon.tests.loadavg.os.getloadavg", return_value=(0.1, 0.2, 0.3)
        ):
            run(config, now=self.now, make_images=True)
        image = self.base / "images" / "load.png"
        self.assertTrue(image.exists())
        self.assertEqual(image.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
