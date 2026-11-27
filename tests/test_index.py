import tempfile
import unittest
from pathlib import Path

from genmon.config import config_from_dict
from genmon.index import generate_index, render_html


class IndexTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.base = Path(self._temporary.name).resolve()
        self.path = self.base / "config.json"

    def config(self, tests):
        return config_from_dict({"tests": tests}, path=self.path)

    def write_log(self, name, content):
        directory = self.base / "data"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / (name + ".log")).write_text(content, encoding="utf-8")

    def write_image(self, name):
        directory = self.base / "images"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / (name + ".png")).write_bytes(b"fake png")

    def test_default_output_and_cards(self):
        config = self.config(
            {
                "ping_one": {"type": "ping", "hostname": "192.0.2.1"},
                "web": {
                    "type": "http",
                    "url": "http://example.com/?a=1&b=2",
                },
            }
        )
        self.write_image("ping_one")
        self.write_log("ping_one", "1700000000:1\n")

        output = generate_index(config)
        self.assertEqual(output, self.base / "images" / "index.html")

        page = output.read_text(encoding="utf-8")
        self.assertIn("ping_one", page)
        self.assertIn('src="ping_one.png"', page)
        self.assertIn(">OK<", page)
        self.assertIn("http://example.com/?a=1&amp;b=2", page)
        self.assertIn("No graph yet", page)
        self.assertIn("Last check:", page)

    def test_custom_output_uses_relative_image_path(self):
        config = self.config(
            {"ping_one": {"type": "ping", "hostname": "192.0.2.1"}}
        )
        self.write_image("ping_one")
        output = self.base / "site" / "index.html"

        generate_index(config, output)

        page = output.read_text(encoding="utf-8")
        self.assertIn('src="../images/ping_one.png"', page)

    def test_statuses(self):
        config = self.config(
            {
                "ok": {"type": "ping", "hostname": "192.0.2.1"},
                "slow": {"type": "ping", "hostname": "192.0.2.2"},
                "down": {"type": "ping", "hostname": "192.0.2.3"},
                "unknown": {"type": "ping", "hostname": "192.0.2.4"},
            }
        )
        self.write_log("ok", "1700000000:1\n")
        self.write_log("slow", "1700000000:-1\n")
        self.write_log("down", "1700000000:0\n")

        page = generate_index(config).read_text(encoding="utf-8")
        self.assertIn(">OK<", page)
        self.assertIn(">Slow<", page)
        self.assertIn(">Down<", page)
        self.assertIn(">No data<", page)

    def test_title_and_targets_are_escaped(self):
        config = self.config(
            {
                "web": {
                    "type": "http",
                    "url": 'http://example.com/?q="x"&a=1',
                }
            }
        )
        output = generate_index(config, title="<script>alert(1)</script>")
        page = output.read_text(encoding="utf-8")

        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&quot;x&quot;", page)
        self.assertIn("&amp;a=1", page)

    def test_empty_config(self):
        page = generate_index(self.config({})).read_text(encoding="utf-8")
        self.assertIn("No tests are configured.", page)

    def test_dns_and_loadavg_targets(self):
        config = self.config(
            {
                "dns": {
                    "type": "dns",
                    "success": "connect",
                    "nameserver1": "192.0.2.53",
                },
                "load": {"type": "loadavg", "red": 4, "yellow": 2},
            }
        )
        page = render_html(config, self.base, "Test")
        self.assertIn("DNS", page)
        self.assertIn("local system", page)


if __name__ == "__main__":
    unittest.main()
