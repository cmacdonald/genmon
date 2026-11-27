import unittest

from genmon.tests.smtp import _banner_domain


class SmtpBannerTests(unittest.TestCase):
    def test_single_line_banner(self):
        self.assertEqual(
            _banner_domain("220 mail.example.com ESMTP Postfix"),
            "mail.example.com",
        )

    def test_multiline_banner_uses_first_line(self):
        self.assertEqual(
            _banner_domain("220-mail.example.com\r\n220 Ready"),
            "mail.example.com",
        )

    def test_trailing_dot_is_removed(self):
        self.assertEqual(
            _banner_domain("220 mail.example.com. ESMTP"),
            "mail.example.com",
        )

    def test_no_domain(self):
        self.assertIsNone(_banner_domain("220"))


if __name__ == "__main__":
    unittest.main()
