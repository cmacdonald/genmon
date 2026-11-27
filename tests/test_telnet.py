import socket
import threading
import unittest

from genmon.tests import telnet
from genmon.tests.base import TestConfigError, TestContext


class TelnetTests(unittest.TestCase):
    def test_connects_to_open_port(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]

        def accept_once():
            try:
                connection, _address = server.accept()
                connection.close()
            except OSError:
                pass

        thread = threading.Thread(target=accept_once, daemon=True)
        thread.start()
        try:
            self.assertEqual(
                telnet.test(
                    {"hostname": "127.0.0.1", "port": port},
                    TestContext(timeout=2),
                ),
                1,
            )
        finally:
            server.close()
            thread.join(timeout=2)

    def test_closed_port_is_down(self):
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()

        self.assertEqual(
            telnet.test(
                {"hostname": "127.0.0.1", "port": port},
                TestContext(timeout=1),
            ),
            0,
        )

    def test_port_is_required(self):
        with self.assertRaises(TestConfigError):
            telnet.test({"hostname": "127.0.0.1"}, TestContext(timeout=1))


if __name__ == "__main__":
    unittest.main()
