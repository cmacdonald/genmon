import tempfile
import unittest
from pathlib import Path

from genmon.logstore import Entry, append_entry, read_entries


class LogStoreTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.path = Path(self._temporary.name) / "nested" / "test.log"

    def test_missing_file_is_empty(self):
        self.assertEqual(read_entries(self.path), [])

    def test_append_creates_newest_first_file(self):
        entries = append_entry(
            self.path, Entry(1000, 1), now=1000, retention_seconds=100
        )
        self.assertEqual(entries, [Entry(1000, 1)])
        self.assertEqual(self.path.read_text(), "1000:1\n")

    def test_append_prepends_and_prunes(self):
        append_entry(self.path, Entry(1000, 1), now=1000, retention_seconds=100)
        append_entry(self.path, Entry(1100, 0), now=1100, retention_seconds=100)
        self.assertEqual(
            self.path.read_text(),
            "1100:0\n1000:1\n",
        )

        entries = append_entry(
            self.path, Entry(1200, -1), now=1200, retention_seconds=100
        )
        self.assertEqual(
            entries,
            [Entry(1200, -1), Entry(1100, 0)],
        )
        self.assertEqual(self.path.read_text(), "1200:-1\n1100:0\n")

    def test_malformed_lines_are_ignored(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(
            "abc:1\n100:2\n100:bad\n:3\n100:4:5\n\n200:-1\n",
            encoding="utf-8",
        )
        self.assertEqual(
            read_entries(self.path),
            [Entry(100, 2), Entry(200, -1)],
        )

    def test_retention_keeps_cutoff_entry(self):
        append_entry(self.path, Entry(900, 1), now=1000, retention_seconds=100)
        entries = append_entry(
            self.path, Entry(1000, 1), now=1000, retention_seconds=100
        )
        self.assertEqual(entries, [Entry(1000, 1), Entry(900, 1)])


if __name__ == "__main__":
    unittest.main()
