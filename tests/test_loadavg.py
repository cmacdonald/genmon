import unittest
from unittest import mock

from genmon.tests import loadavg
from genmon.tests.base import TestConfigError, TestContext


class LoadAvgTests(unittest.TestCase):
    def test_thresholds(self):
        with mock.patch(
            "genmon.tests.loadavg.os.getloadavg", return_value=(0.5, 2.5, 3.5)
        ):
            self.assertEqual(
                loadavg.test(
                    {"red": 4, "yellow": 2, "load": 1}, TestContext()
                ),
                -1,
            )
            self.assertEqual(
                loadavg.test(
                    {"red": 2, "yellow": 1, "load": 1}, TestContext()
                ),
                0,
            )
            self.assertEqual(
                loadavg.test(
                    {"red": 4, "yellow": 3, "load": 1}, TestContext()
                ),
                1,
            )

    def test_load_index(self):
        with mock.patch(
            "genmon.tests.loadavg.os.getloadavg", return_value=(0.5, 2.5, 3.5)
        ):
            self.assertEqual(
                loadavg.test(
                    {"red": 1, "yellow": 0.1, "load": 0}, TestContext()
                ),
                -1,
            )
            self.assertEqual(
                loadavg.test(
                    {"red": 1, "yellow": 0.1, "load": 2}, TestContext()
                ),
                0,
            )

    def test_missing_threshold_is_config_error(self):
        with self.assertRaises(TestConfigError):
            loadavg.test({"yellow": 2}, TestContext())

    def test_invalid_load_index_is_config_error(self):
        with self.assertRaises(TestConfigError):
            loadavg.test({"red": 4, "yellow": 2, "load": 9}, TestContext())

    def test_missing_getloadavg_is_treated_as_zero(self):
        with mock.patch(
            "genmon.tests.loadavg.os.getloadavg", side_effect=OSError
        ):
            self.assertEqual(
                loadavg.test({"red": 4, "yellow": 2}, TestContext()), 1
            )


if __name__ == "__main__":
    unittest.main()
