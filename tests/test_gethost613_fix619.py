"""Foreign-Host GET must not read worker names or reports.

The local-Host check used to run only for POST, so a DNS-rebinding
page resolving to 127.0.0.1 could GET /workers and /reports with a
foreign Host header and read the records. The same local-Host check
now applies to every request: a foreign (or missing/malformed) Host
is refused with a named 403 before any record is read, while local
hosts pass whatever case the header name or value arrives in.
"""

import http.client
import os
import tempfile
import threading
import unittest
from datetime import date, timedelta
from wsgiref.simple_server import make_server

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GetHostTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db)
        self.c = Client(self.app)
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        today = date.today()
        opened = today - timedelta(days=30)
        hire = today - timedelta(days=7)
        status, _h, _b = self.c.post(
            "/sites",
            {
                "name": "Pier619",
                "opened_date": opened.isoformat(),
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\n"
            f"W619-01,Worker619 Name,Carpenter,Pier619,{hire.isoformat()},"
            "employee\n"
        ).encode()
        _s, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster619.csv", roster)},
        )
        self.assertIn("1 added", body)

    def tearDown(self):
        os.unlink(self.db)

    def test_foreign_host_get_workers_and_reports_refused_named(self):
        for path in ("/workers", "/reports", "/"):
            status, _h, body = self.c.request("GET", path, host="evil619.example")
            self.assertTrue(status.startswith("403"), (path, status))
            self.assertIn("evil619.example", body)
            self.assertNotIn("Worker619 Name", body)

    def test_local_host_case_normalized(self):
        for host in ("127.0.0.1:8761", "LOCALHOST:8761", "LocalHost", "[::1]:8761"):
            status, _h, body = self.c.request("GET", "/workers", host=host)
            self.assertEqual(status, "200 OK", host)
            self.assertIn("Worker619 Name", body)

    def test_missing_and_malformed_host_refused_named(self):
        for host in ("", "[::1", "127.0.0.1@evil619.example"):
            status, _h, body = self.c.request("GET", "/workers", host=host)
            self.assertTrue(status.startswith("403"), (host, status))
            self.assertNotIn("Worker619 Name", body)

    def test_foreign_host_post_still_refused_named(self):
        token = self.c.token()
        status, _h, body = self.c.request(
            "POST",
            "/sites",
            {"name": "Evil619", "csrf_token": token},
            host="EVIL619.EXAMPLE",
        )
        self.assertTrue(status.startswith("403"), status)
        self.assertIn("EVIL619.EXAMPLE", body)

    def test_real_handler_header_name_and_value_case(self):
        server = make_server("127.0.0.1", 0, self.app)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:

            def raw_get(header_name, host_value):
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn.putrequest(
                    "GET", "/workers", skip_host=True, skip_accept_encoding=True
                )
                conn.putheader(header_name, host_value)
                conn.endheaders()
                response = conn.getresponse()
                payload = response.read().decode("utf-8", "replace")
                conn.close()
                return response.status, payload

            status, body = raw_get("hOsT", "evil619.example")
            self.assertEqual(status, 403)
            self.assertIn("evil619.example", body)
            self.assertNotIn("Worker619 Name", body)

            status, body = raw_get("HOST", f"LOCALHOST:{port}")
            self.assertEqual(status, 200)
            self.assertIn("Worker619 Name", body)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=10)


if __name__ == "__main__":
    unittest.main()
