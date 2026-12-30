"""Startup environment overrides are read as typed, never guessed.

``SITEWARD_PORT=87_61`` used to start silently on 8761, an empty
``SITEWARD_DB`` opened a temporary database that vanished at exit
with the day's records, and an unusable port or host died with a
raw traceback.  Every override now refuses startup by name --
exit 1, no traceback, no database file created -- while a plain
value (Arabic-Indic digits, space/tab padding) starts as before.
"""

import http.client
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def arabic_indic(number: int) -> str:
    return "".join(chr(0x660 + int(digit)) for digit in str(number))


class StartupEnvTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp(prefix="startup-env-")
        self.db = os.path.join(self.dir, "siteward.db")

    def env(self, **overrides: str) -> dict[str, str]:
        env = dict(os.environ)
        env["PYTHONPATH"] = ROOT
        env["SITEWARD_DB"] = self.db
        env["SITEWARD_HOST"] = "127.0.0.1"
        env["SITEWARD_PORT"] = str(free_port())
        env.update(overrides)
        return env

    def run_refused(self, **overrides: str) -> str:
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "siteward"],
                cwd=self.dir,
                env=self.env(**overrides),
                capture_output=True,
                text=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            self.fail(f"program kept serving with {overrides!r}")
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, output)
        self.assertNotIn("Traceback", output)
        return output

    def test_poisoned_values_refused_by_name_nothing_created(self) -> None:
        cases = [
            ({"SITEWARD_PORT": "87_61"}, "SITEWARD_PORT"),
            ({"SITEWARD_PORT": "+8761"}, "SITEWARD_PORT"),
            ({"SITEWARD_PORT": "\x0b8761"}, "SITEWARD_PORT"),
            ({"SITEWARD_PORT": "8761.0"}, "SITEWARD_PORT"),
            ({"SITEWARD_PORT": ""}, "SITEWARD_PORT"),
            ({"SITEWARD_PORT": "65536"}, "SITEWARD_PORT"),
            ({"SITEWARD_PORT": "-1"}, "SITEWARD_PORT"),
            ({"SITEWARD_PORT": "9" * 5000}, "SITEWARD_PORT"),
            ({"SITEWARD_HOST": ""}, "SITEWARD_HOST"),
            ({"SITEWARD_HOST": "   "}, "SITEWARD_HOST"),
            ({"SITEWARD_HOST": "\t127.0.0.1\x1b"}, "SITEWARD_HOST"),
            ({"SITEWARD_DB": ""}, "SITEWARD_DB"),
            ({"SITEWARD_DB": "bad\x1bname.db"}, "SITEWARD_DB"),
            ({"SITEWARD_ERROR_LOG": ""}, "SITEWARD_ERROR_LOG"),
            ({"SITEWARD_ERROR_LOG": "bad\x7fname.log"}, "SITEWARD_ERROR_LOG"),
        ]
        for overrides, variable in cases:
            with self.subTest(overrides=overrides):
                output = self.run_refused(**overrides)
                self.assertIn(f"Siteward cannot start: {variable}", output)
                self.assertEqual(os.listdir(self.dir), [])

    def test_clean_typed_values_start_and_busy_port_refused(self) -> None:
        port = free_port()
        proc = subprocess.Popen(
            [sys.executable, "-m", "siteward"],
            cwd=self.dir,
            env=self.env(SITEWARD_PORT=f" \t{arabic_indic(port)} "),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            body = ""
            for _ in range(300):
                if proc.poll() is not None:
                    break
                try:
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                    conn.request("GET", "/healthz")
                    response = conn.getresponse()
                    body = response.read().decode()
                    conn.close()
                    if response.status == 200:
                        break
                except OSError:
                    time.sleep(0.1)
            self.assertEqual(body.strip(), "ok")
            self.assertTrue(os.path.exists(self.db))
            output = self.run_refused(SITEWARD_PORT=str(port))
            self.assertIn("cannot listen", output)
            self.assertIn(str(port), output)
        finally:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    unittest.main()
