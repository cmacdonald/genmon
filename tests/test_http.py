import http.server
import threading
import unittest

from genmon.tests import http as http_check
from genmon.tests.base import TestConfigError, TestContext


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ok":
            body = b"Hello World"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def log_message(self, _format, *args):
        pass


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = "http://127.0.0.1:%d" % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_connect_success(self):
        self.assertEqual(
            http_check.test(
                {"url": self.base_url + "/ok", "success": "connect"},
                TestContext(timeout=2),
            ),
            1,
        )

    def test_match_is_case_insensitive(self):
        self.assertEqual(
            http_check.test(
                {
                    "url": self.base_url + "/ok",
                    "success": "match",
                    "match": "hello",
                },
                TestContext(timeout=2),
            ),
            1,
        )

    def test_match_failure(self):
        self.assertEqual(
            http_check.test(
                {
                    "url": self.base_url + "/ok",
                    "success": "match",
                    "match": "goodbye",
                },
                TestContext(timeout=2),
            ),
            0,
        )

    def test_http_error_is_down(self):
        self.assertEqual(
            http_check.test(
                {"url": self.base_url + "/missing", "success": "connect"},
                TestContext(timeout=2),
            ),
            0,
        )

    def test_missing_url_is_config_error(self):
        with self.assertRaises(TestConfigError):
            http_check.test({}, TestContext(timeout=2))

    def test_invalid_match_regex_is_config_error(self):
        with self.assertRaises(TestConfigError):
            http_check.test(
                {
                    "url": self.base_url + "/ok",
                    "success": "match",
                    "match": "(",
                },
                TestContext(timeout=2),
            )


if __name__ == "__main__":
    unittest.main()
