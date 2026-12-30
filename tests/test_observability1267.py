"""Structured logging and metrics an operator can actually read.

One JSON log line per request (method, redacted path, status,
duration; never the query string, form fields, or a worker id), and
GET /metrics in Prometheus text format counting the requests this
process really served. No record data in either.
"""

import json
import os
import tempfile
import unittest

import structlog

from siteward.observability import configure_logging, redact_path
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservabilityTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="observability1267-")
        self.db = os.path.join(self.dir, "siteward.db")
        self.app = SitewardApp(self.db)
        self.client = Client(self.app)

    def test_metrics_counts_requests_this_process_served(self):
        self.client.request("GET", "/healthz")
        self.client.request("GET", "/no-such-page1267")
        status, headers, body = self.client.request("GET", "/metrics")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("text/plain", headers.get("Content-Type", ""))
        self.assertIn('siteward_http_requests_total{method="GET",status="200"} 1', body)
        self.assertIn('siteward_http_requests_total{method="GET",status="404"} 1', body)
        self.assertIn("siteward_http_request_duration_seconds_count 2", body)
        self.assertIn("siteward_process_uptime_seconds", body)
        self.assertIn("siteward_unexpected_errors_total 0", body)

    def test_metrics_refuses_foreign_host_and_post_without_token(self):
        status, _headers, _body = self.client.request(
            "GET", "/metrics", host="example.invalid"
        )
        self.assertTrue(status.startswith("403"), status)
        status, _headers, _body = self.client.request("POST", "/metrics")
        self.assertTrue(status.startswith("403"), status)

    def test_request_log_is_json_without_query_or_worker_id(self):
        configure_logging()
        with structlog.testing.capture_logs() as logs:
            self.client.request("GET", "/workers/EMP-1267?secret=name1267")
        completed = [e for e in logs if e.get("event") == "request_completed"]
        self.assertEqual(len(completed), 1, logs)
        entry = completed[0]
        self.assertEqual(entry["method"], "GET")
        self.assertEqual(entry["path"], "/workers/{id}")
        self.assertEqual(entry["status"], 404)
        self.assertIn("duration_ms", entry)
        self.assertNotIn("EMP-1267", json.dumps(entry))
        self.assertNotIn("name1267", json.dumps(entry))

    def test_redact_path_numeric_segments(self):
        self.assertEqual(redact_path("/sites/12/edit"), "/sites/{id}/edit")
        self.assertEqual(redact_path("/healthz"), "/healthz")
        self.assertEqual(redact_path("/"), "/")


if __name__ == "__main__":
    unittest.main()
