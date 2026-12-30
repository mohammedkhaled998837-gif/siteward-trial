"""The local error log must not carry a worker's employee id.

Hand expectation: a request for /workers/EMP-42/edit that fails
unexpectedly writes an error-log line "GET /workers/{id}/edit";
the employee id EMP-42 appears nowhere in the log file, matching
the structured request log, which already redacts the path.
"""

import os
import tempfile
import unittest

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ErrorLogPathRedactedTests(unittest.TestCase):
    def test_employee_id_not_in_error_log(self):
        directory = tempfile.mkdtemp(prefix="error-log-reader1-")
        db = os.path.join(directory, "siteward.db")
        store.connect(db).close()
        app = SitewardApp(db)
        client = Client(app)

        def boom(conn, method, path, q, f, files):
            raise RuntimeError("boom")

        app.route = boom
        status, _headers, _body = client.request("GET", "/workers/EMP-42/edit")
        self.assertIn("500", status)
        with open(db + ".error.log", encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("GET /workers/{id}/edit", text)
        self.assertNotIn("EMP-42", text)


if __name__ == "__main__":
    unittest.main()
