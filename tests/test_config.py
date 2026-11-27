import json
import tempfile
import unittest
from pathlib import Path

from genmon.config import ConfigError, load_config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.base = Path(self._temporary.name).resolve()
        self.path = self.base / "config.json"

    def write(self, value):
        self.path.write_text(json.dumps(value), encoding="utf-8")

    def test_defaults_and_relative_paths(self):
        self.write({"tests": {"ping": {"type": "ping", "hostname": "127.0.0.1"}}})
        config = load_config(self.path)

        self.assertEqual(config.settings.data_dir, self.base / "data")
        self.assertEqual(config.settings.image_dir, self.base / "images")
        self.assertIsNone(config.settings.proxy)
        self.assertEqual(config.settings.timeout, 10.0)
        self.assertEqual(config.settings.retention_seconds, 90000)
        self.assertEqual(config.graph.width, 500)
        self.assertEqual(config.graph.height, 60)
        self.assertEqual(config.graph.minutes_per_pixel, 3.0)
        self.assertEqual(config.tests["ping"].type, "ping")
        self.assertEqual(config.tests["ping"].options["hostname"], "127.0.0.1")

    def test_path_overrides_are_relative_to_config(self):
        self.write({"tests": {"ping": {"type": "ping", "hostname": "127.0.0.1"}}})
        config = load_config(
            self.path,
            data_dir=Path("history"),
            image_dir=Path("/tmp/genmon-images"),
        )
        self.assertEqual(config.settings.data_dir, self.base / "history")
        self.assertEqual(
            config.settings.image_dir, Path("/tmp/genmon-images").resolve()
        )

    def test_nested_options_and_type_is_normalised(self):
        self.write(
            {
                "tests": {
                    "web": {
                        "type": "HTTP",
                        "options": {"url": "https://example.com/"},
                        "success": "connect",
                    }
                }
            }
        )
        config = load_config(self.path)
        self.assertEqual(config.tests["web"].type, "http")
        self.assertEqual(
            config.tests["web"].options,
            {"url": "https://example.com/", "success": "connect"},
        )

    def test_duplicate_option_in_inline_and_nested_is_rejected(self):
        self.write(
            {
                "tests": {
                    "web": {
                        "type": "http",
                        "url": "https://example.com/",
                        "options": {"url": "https://example.org/"},
                    }
                }
            }
        )
        with self.assertRaisesRegex(ConfigError, "both inline and in 'options'"):
            load_config(self.path)

    def test_invalid_test_name_is_rejected(self):
        self.write({"tests": {"../evil": {"type": "ping", "hostname": "x"}}})
        with self.assertRaisesRegex(ConfigError, "invalid test name"):
            load_config(self.path)

    def test_unknown_top_level_key_is_rejected(self):
        self.write({"tests": {}, "extra": True})
        with self.assertRaisesRegex(ConfigError, "unknown top-level"):
            load_config(self.path)

    def test_missing_tests_is_rejected(self):
        self.write({"settings": {}})
        with self.assertRaisesRegex(ConfigError, "missing required"):
            load_config(self.path)

    def test_invalid_json_reports_position(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "invalid JSON"):
            load_config(self.path)

    def test_missing_file(self):
        with self.assertRaisesRegex(ConfigError, "not found"):
            load_config(self.base / "missing.json")

    def test_explicit_retention(self):
        self.write(
            {
                "settings": {"retention_seconds": 3600},
                "tests": {"ping": {"type": "ping", "hostname": "127.0.0.1"}},
            }
        )
        config = load_config(self.path)
        self.assertEqual(config.settings.retention_seconds, 3600)

    def test_invalid_graph_dimensions(self):
        self.write(
            {
                "graph": {"width": 0},
                "tests": {"ping": {"type": "ping", "hostname": "127.0.0.1"}},
            }
        )
        with self.assertRaisesRegex(ConfigError, "graph.width"):
            load_config(self.path)


if __name__ == "__main__":
    unittest.main()
