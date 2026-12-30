"""A form field sent twice with different values is ambiguous: the
submission is refused naming the field, whichever encoding carried
it, instead of silently keeping the first or the last value. A case
description respelled with zero-width characters is the same case.
A report site id too large to exist is named, never a server error."""

import io
from urllib.parse import urlencode

from tests.test_breaker_fixes import BreakerBase

ZWSP = chr(0x200B)


class DupField573Tests(BreakerBase):
    def raw_post(self, path, body, ctype):
        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "CONTENT_LENGTH": str(len(body)),
            "CONTENT_TYPE": ctype,
            "wsgi.input": io.BytesIO(body),
            "HTTP_HOST": "127.0.0.1:8761",
            "HTTP_ORIGIN": "http://127.0.0.1:8761",
        }
        captured = {}

        def start_response(status, headers):
            captured["status"] = status

        payload = b"".join(self.c.app(environ, start_response))
        return captured["status"], payload.decode("utf-8", "replace")

    def test_urlencoded_conflicting_duplicates_refused_named(self):
        pairs = [
            ("csrf_token", self.c.token()),
            ("title", "First577 title"),
            ("title", "Second577 title"),
            ("site_id", str(self.riv)),
            ("owner", "Karim577"),
            ("due_date", "2027-02-01"),
            ("due_date", "2027-03-01"),
        ]
        status, body = self.raw_post(
            "/actions/new",
            urlencode(pairs).encode(),
            "application/x-www-form-urlencoded",
        )
        self.assertTrue(status.startswith("400"), (status, body))
        self.assertIn("title", body)
        self.assertIn("due_date", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])

    def test_multipart_conflicting_duplicates_refused_named(self):
        boundary = "----dup577"
        parts = [
            ("csrf_token", self.c.token()),
            ("title", "First577 title"),
            ("title", "Second577 title"),
            ("site_id", str(self.riv)),
            ("owner", "Karim577"),
            ("due_date", "2027-02-01"),
        ]
        body = b"".join(
            f"--{boundary}\r\nContent-Disposition: form-data; "
            f'name="{name}"\r\n\r\n{value}\r\n'.encode()
            for name, value in parts
        )
        body += f"--{boundary}--\r\n".encode()
        status, text = self.raw_post(
            "/actions/new", body, f"multipart/form-data; boundary={boundary}"
        )
        self.assertTrue(status.startswith("400"), (status, text))
        self.assertIn("title", text)
        self.assertIn("Nothing was saved", text)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])

    def test_same_value_twice_is_one_submission(self):
        pairs = [
            ("csrf_token", self.c.token()),
            ("title", "Guard577"),
            ("title", "Guard577"),
            ("site_id", str(self.riv)),
            ("owner", "Karim577"),
            ("due_date", "2027-02-01"),
        ]
        status, body = self.raw_post(
            "/actions/new",
            urlencode(pairs).encode(),
            "application/x-www-form-urlencoded",
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sql("SELECT title FROM actions"), [("Guard577",)])

    def test_zwsp_respelled_case_description_is_same_case(self):
        status, _h, _b = self.injury(description="case577 cut")
        self.assertTrue(status.startswith("303"), status)
        for variant in (f"case{ZWSP}577 cut", "CASE577  CUT", " case577 cut "):
            _s, _h, body = self.injury(description=variant)
            self.assertIn("already recorded", body, variant)
            self.assertIn("Nothing was saved", body, variant)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])
        status, _h, _b = self.injury(
            description=f"case{ZWSP}577 cut",
            confirm_separate_case="1",
            separate_case_reason="Second577 cut, other hand",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(2,)])

    def test_huge_report_site_named_not_server_error(self):
        for path in (
            "/reports?site=99999999999999999999",
            "/reports.csv?site=99999999999999999999",
            "/reports/owner?site=99999999999999999999",
        ):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("400"), (path, status, body))
            self.assertIn("99999999999999999999", body, path)
            self.assertIn("does not exist", body, path)
