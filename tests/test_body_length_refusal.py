"""Oversized or malformed declared bodies are refused unread."""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp


class UnreadableBody:
    """A request stream that must never be touched."""

    def __init__(self):
        self.reads = 0

    def read(self, _size=-1):
        self.reads += 1
        raise AssertionError("declared body was read before refusal")


class BodyLengthRefusalTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15))

    def tearDown(self):
        os.unlink(self.db)

    def request(self, content_length):
        stream = UnreadableBody()
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = headers

        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/import/roster",
            "QUERY_STRING": "",
            "CONTENT_TYPE": "application/x-www-form-urlencoded",
            "CONTENT_LENGTH": content_length,
            "HTTP_HOST": "127.0.0.1",
            "wsgi.input": stream,
        }
        payload = b"".join(self.app(environ, start_response))
        return captured["status"], payload.decode("utf-8"), stream.reads

    def test_over_limit_refused_before_reading(self):
        for declared in (str(20 * 1024 * 1024 + 1), "9" * 5000):
            with self.subTest(digits=len(declared)):
                status, body, reads = self.request(declared)
                self.assertTrue(status.startswith("413"), status)
                self.assertIn("20 MB", body)
                self.assertIn("0 imported", body)
                self.assertIn("Nothing was saved", body)
                self.assertEqual(reads, 0)

    def test_malformed_length_refused_before_reading(self):
        for declared in ("abc", "-1", "+5", "1_0", "²"):
            with self.subTest(declared=declared):
                status, body, reads = self.request(declared)
                self.assertTrue(status.startswith("400"), status)
                self.assertIn("Content-Length", body)
                self.assertIn("Nothing was saved", body)
                self.assertEqual(reads, 0)


if __name__ == "__main__":
    unittest.main()
