"""The six import/form bugs: each test here must fail before its fix.

1. Windows-1256 Arabic CSV: explicit encoding choice, strict decode.
2. Same file applied twice: rejected by file identity, totals unchanged.
3. Empty required cell: error with line number, never a program value.
4. Foreign Origin/Host POST and missing CSRF token: rejected.
5. All-invalid file: reports 0 imported, never success/applied.
6. Semicolon CSV: imports with delimiter shown, or clear rejection.
"""

import io
import os
import re
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp

ROSTER_HEADER = "employee_id,full_name,job_title,site,hire_date,employment_type\n"


class Client:
    def __init__(self, app):
        self.app = app

    def request(
        self,
        method,
        path,
        fields=None,
        files=None,
        origin="http://127.0.0.1:8761",
        host="127.0.0.1:8761",
    ):
        fields = dict(fields or {})
        if "?" in path:
            path, query = path.split("?", 1)
        else:
            query = ""
        if files:
            boundary = "----sitewardtest"
            chunks = []
            for name, value in fields.items():
                chunks.append(
                    f"--{boundary}\r\nContent-Disposition: form-data; "
                    f'name="{name}"\r\n\r\n{value}\r\n'.encode()
                )
            for name, (filename, data) in files.items():
                chunks.append(
                    f"--{boundary}\r\nContent-Disposition: form-data; "
                    f'name="{name}"; filename="{filename}"\r\n'
                    "Content-Type: text/csv\r\n\r\n".encode()
                    + data
                    + b"\r\n"
                )
            body = b"".join(chunks) + f"--{boundary}--\r\n".encode()
            ctype = f"multipart/form-data; boundary={boundary}"
        elif method == "POST":
            from urllib.parse import urlencode

            body = urlencode(fields).encode()
            ctype = "application/x-www-form-urlencoded"
        else:
            body, ctype = b"", ""
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": query,
            "CONTENT_LENGTH": str(len(body)),
            "CONTENT_TYPE": ctype,
            "wsgi.input": io.BytesIO(body),
            "HTTP_HOST": host,
        }
        if origin:
            environ["HTTP_ORIGIN"] = origin
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)

        payload = b"".join(self.app(environ, start_response))
        return (
            captured["status"],
            captured["headers"],
            payload.decode("utf-8", "replace"),
        )

    def token(self):
        _s, _h, body = self.request("GET", "/settings")
        m = re.search(r"name=.csrf_token. value=.([0-9a-f]+).", body)
        return m.group(1) if m else ""

    def post(self, path, fields=None, files=None, **kw):
        fields = dict(fields or {})
        fields.setdefault("csrf_token", self.token())
        return self.request("POST", path, fields, files, **kw)


class BugTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.client = Client(SitewardApp(self.db))
        self.client.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.client.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def workers(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT employee_id, full_name FROM workers ORDER BY employee_id"
        ).fetchall()
        conn.close()
        return rows

    def upload_roster(self, data, encoding="utf-8", filename="roster.csv"):
        return self.client.post(
            "/import/roster", {"encoding": encoding}, files={"file": (filename, data)}
        )

    def test_1_windows1256_arabic_names_preserved_exactly(self):
        text = (
            ROSTER_HEADER + "E001,أحمد الشريف,Carpenter,Riverside Tower,2024-01-08,"
            "employee\n"
        )
        status, _h, _body = self.upload_roster(
            text.encode("cp1256"), encoding="windows-1256"
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(self.workers(), [("E001", "أحمد الشريف")])

    def test_1b_wrong_encoding_rejected_clearly_nothing_lost(self):
        text = (
            ROSTER_HEADER + "E001,أحمد الشريف,Carpenter,Riverside Tower,2024-01-08,"
            "employee\n"
        )
        _status, _h, body = self.upload_roster(text.encode("cp1256"), encoding="utf-8")
        self.assertEqual(self.workers(), [])
        self.assertIn("0 imported", body)
        self.assertIn("encoding", body.lower())

    def test_2_same_file_applied_twice_rejected_totals_unchanged(self):
        data = (
            ROSTER_HEADER + "E001,Omar Hassan,Carpenter,Riverside Tower,2024-01-08,"
            "employee\n"
        ).encode()
        _s, _h, first = self.upload_roster(data)
        self.assertIn("1 added", first)
        _s, _h, second = self.upload_roster(data)
        self.assertIn("already applied", second.lower())
        self.assertIn("0 imported", second)
        self.assertEqual(self.workers(), [("E001", "Omar Hassan")])

    def test_3_empty_required_cells_error_with_line_number(self):
        data = (
            ROSTER_HEADER + "E001,Omar Hassan,Carpenter,Riverside Tower,2024-01-08,"
            "employee\n"
            ",,,,,\n"
        ).encode()
        _s, _h, body = self.upload_roster(data)
        self.assertIn("Line 3", body)
        self.assertIn("0 imported", body)
        self.assertEqual(self.workers(), [])

    def test_4_cross_origin_post_and_missing_token_rejected(self):
        token = self.client.token()
        status, _h, _b = self.client.request(
            "POST",
            "/sites",
            {"name": "Evil Site", "csrf_token": token},
            origin="http://evil.example",
        )
        self.assertTrue(status.startswith("403"), status)
        status, _h, _b = self.client.request(
            "POST", "/sites", {"name": "No Token Site"}
        )
        self.assertTrue(status.startswith("403"), status)
        status, _h, _b = self.client.request(
            "POST",
            "/sites",
            {"name": "Foreign Host", "csrf_token": token},
            host="evil.example",
        )
        self.assertTrue(status.startswith("403"), status)
        conn = sqlite3.connect(self.db)
        names = [r[0] for r in conn.execute("SELECT name FROM sites")]
        conn.close()
        self.assertEqual(names, ["Riverside Tower"])

    def test_5_all_invalid_file_reports_zero_imported_never_success(self):
        data = (
            ROSTER_HEADER + "E001,,Carpenter,Nowhere,not-a-date,employee\n"
            "E002,,Welder,Nowhere,also-bad,employee\n"
        ).encode()
        _s, _h, body = self.upload_roster(data)
        self.assertIn("0 imported", body)
        self.assertNotIn("success", body.lower())
        self.assertNotIn("applied", body.lower())
        self.assertEqual(self.workers(), [])

    def test_6_semicolon_csv_imports_with_delimiter_shown(self):
        text = (
            "employee_id;full_name;job_title;site;hire_date;"
            "employment_type\n"
            "E001;Omar Hassan;Carpenter;Riverside Tower;2024-01-08;"
            "employee\n"
        )
        _s, _h, body = self.upload_roster(text.encode())
        self.assertEqual(self.workers(), [("E001", "Omar Hassan")])
        self.assertIn("semicolon", body.lower())


if __name__ == "__main__":
    unittest.main()
