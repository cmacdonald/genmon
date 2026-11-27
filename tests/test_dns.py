import importlib.util
import unittest
from unittest import mock

from genmon.tests import dns as dns_check
from genmon.tests.base import TestConfigError, TestContext

HAS_DNSPYTHON = importlib.util.find_spec("dns") is not None


class FakeRecord:
    def __init__(self, address):
        self.address = address

    def __str__(self):
        return self.address


class FakeResolver:
    def __init__(self, configure=True):
        self.configure = configure
        self.nameservers = []
        self.timeout = None
        self.lifetime = None
        self.answer = [FakeRecord("192.0.2.10")]
        self.error = None

    def resolve(self, hostname, record_type):
        if self.error is not None:
            raise self.error
        return self.answer


@unittest.skipUnless(HAS_DNSPYTHON, "dnspython is not installed")
class DnsTests(unittest.TestCase):
    def test_connect_mode(self):
        fake = FakeResolver()
        with mock.patch("dns.resolver.Resolver", return_value=fake):
            self.assertEqual(
                dns_check.test({"success": "connect"}, TestContext()), 1
            )
        self.assertTrue(fake.configure)
        self.assertEqual(fake.timeout, 10.0)
        self.assertEqual(fake.lifetime, 10.0)

    def test_a_match_success_and_failure(self):
        fake = FakeResolver()
        with mock.patch("dns.resolver.Resolver", return_value=fake):
            self.assertEqual(
                dns_check.test(
                    {
                        "success": "A-match",
                        "hostname": "example.com",
                        "ip": "192.0.2.10",
                    },
                    TestContext(),
                ),
                1,
            )
            self.assertEqual(
                dns_check.test(
                    {
                        "success": "A-match",
                        "hostname": "example.com",
                        "ip": "192.0.2.11",
                    },
                    TestContext(),
                ),
                0,
            )

    def test_nxdomain_is_down(self):
        import dns.resolver

        fake = FakeResolver()
        fake.error = dns.resolver.NXDOMAIN()
        with mock.patch("dns.resolver.Resolver", return_value=fake):
            self.assertEqual(
                dns_check.test(
                    {
                        "success": "A-match",
                        "hostname": "missing.example",
                        "ip": "192.0.2.10",
                    },
                    TestContext(),
                ),
                0,
            )

    def test_nameservers_are_passed_to_resolver(self):
        fake = FakeResolver()
        with mock.patch("dns.resolver.Resolver", return_value=fake):
            def resolve_name(value):
                if value == "ns1.example":
                    return "192.0.2.53"
                return value

            with mock.patch(
                "genmon.tests.dns.socket.gethostbyname",
                side_effect=resolve_name,
            ):
                dns_check.test(
                    {
                        "success": "connect",
                        "nameserver1": "ns1.example",
                        "nameserver2": "192.0.2.54",
                    },
                    TestContext(),
                )
        self.assertEqual(fake.nameservers, ["192.0.2.53", "192.0.2.54"])

    def test_a_match_requires_hostname_and_ip(self):
        with self.assertRaises(TestConfigError):
            dns_check.test({"success": "A-match"}, TestContext())


if __name__ == "__main__":
    unittest.main()
