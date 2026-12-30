"""``--help`` prints usage and exits; it never starts the server.

Asking for help must not open or create a database, bind a port, or
serve: the safety manager runs it to see how to start the program
and which environment variables exist, then starts it for real.
An argument the program does not know is refused by name with
nothing started, instead of being silently ignored while the
server comes up.
"""

import os
import subprocess
import sys
import tempfile
import unittest


def run_program(arguments, db_path):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ)
    env["SITEWARD_DB"] = db_path
    env["SITEWARD_PORT"] = "0"
    env["PYTHONPATH"] = root
    return subprocess.run(
        [sys.executable, "-m", "siteward", *arguments],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )


class HelpTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="help4744-")
        self.db = os.path.join(self.dir, "help.db")

    def test_help_prints_usage_and_creates_nothing(self):
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                proc = run_program([flag], self.db)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertIn("usage:", proc.stdout)
                self.assertIn("SITEWARD_PORT", proc.stdout)
                self.assertIn("8761", proc.stdout)
                self.assertIn("SITEWARD_DB", proc.stdout)
                self.assertIn("SITEWARD_HOST", proc.stdout)
                self.assertFalse(os.path.exists(self.db))

    def test_unknown_argument_refused_by_name_nothing_started(self):
        proc = run_program(["--bogus4744"], self.db)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("--bogus4744", proc.stdout + proc.stderr)
        self.assertIn("nothing was started", proc.stdout + proc.stderr)
        self.assertFalse(os.path.exists(self.db))


if __name__ == "__main__":
    unittest.main()
