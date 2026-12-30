"""A corrupt database file is refused by name, never a traceback.

If the database path holds a file that is not a readable SQLite
database (a text file copied over it, a truncated restore), the
program must say so in words the safety manager can act on -- at
startup before serving, and on screen if the file is swapped while
the program runs.  The file itself is left byte-for-byte unchanged
and unlocked, so it can be set aside and a backup restored.
"""

import os
import subprocess
import sys
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

CORRUPT = b"this is not a sqlite database, it is a text file\n" * 40


def open_fds_for(path):
    """How many of this process's open files point at path."""
    fd_dir = "/proc/self/fd"
    if not os.path.isdir(fd_dir):
        return 0
    target = os.path.realpath(path)
    count = 0
    for name in os.listdir(fd_dir):
        try:
            if os.path.realpath(os.path.join(fd_dir, name)) == target:
                count += 1
        except OSError:
            pass
    return count


class CorruptDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="corrupt-db-")
        self.db = os.path.join(self.dir, "corrupt.db")
        with open(self.db, "wb") as fh:
            fh.write(CORRUPT)

    def assert_named_refusal(self, text):
        self.assertIn("corrupt or not a Siteward database", text)
        self.assertIn("nothing was changed", text)
        self.assertIn("restore", text)
        self.assertNotIn("Traceback", text)

    def assert_file_untouched_and_unlocked(self):
        with open(self.db, "rb") as fh:
            self.assertEqual(fh.read(), CORRUPT)
        self.assertEqual(open_fds_for(self.db), 0)
        moved = self.db + ".aside"
        os.rename(self.db, moved)
        os.rename(moved, self.db)

    def test_program_refuses_corrupt_database_before_serving(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = dict(os.environ)
        env["SITEWARD_DB"] = self.db
        env["SITEWARD_PORT"] = "0"
        env["PYTHONPATH"] = root
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "siteward"],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            self.fail(
                "program kept serving with a corrupt database "
                "instead of refusing it by name at startup"
            )
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0, output)
        self.assertIn("cannot start", output)
        self.assert_named_refusal(output)
        self.assertNotIn("Siteward at", output)
        self.assert_file_untouched_and_unlocked()

    def test_missing_folder_is_not_called_corrupt(self):
        # A path in a folder that does not exist is a path problem,
        # not a corrupt file: the refusal must not send the user to
        # restore a backup over a healthy database.
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = dict(os.environ)
        env["SITEWARD_DB"] = os.path.join(self.dir, "no-such-folder", "x.db")
        env["SITEWARD_PORT"] = "0"
        env["PYTHONPATH"] = root
        proc = subprocess.run(
            [sys.executable, "-m", "siteward"],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0, output)
        self.assertIn("cannot start", output)
        self.assertIn("could not be opened", output)
        self.assertNotIn("corrupt", output)
        self.assertNotIn("Traceback", output)

    def test_request_shows_named_refusal_not_traceback(self):
        client = Client(SitewardApp(self.db))
        status, _headers, body = client.request("GET", "/")
        self.assertTrue(status.startswith("503"), status)
        self.assert_named_refusal(body)
        self.assertNotIn("Server error", body)
        self.assert_file_untouched_and_unlocked()


if __name__ == "__main__":
    unittest.main()
