"""Hazards CSV export uses the canonical cell guard (sheet 4458).

Hand calculation first. Two hazard rows seeded by direct SQL, because
the form strips fields and always stores text, so only a legacy or
direct-DB row can carry these values:
- HZ-TAB reporter is "\\t=1+1": a spreadsheet reads a leading tab then
  a formula, so the exported cell must be "'\\t=1+1" (quote prefix),
  the same guard every other board already applies.
- HZ-NULL reporter and immediate_action are NULL (both columns are
  nullable with DEFAULT ''): the exported cells must be empty, and
  the export must not crash.
Every other cell is byte-identical to the stored value. Both rows
are live open at 2027-01-11, aged 3 and 2 days, so the register
median_open_age_days on every row is (3 + 2) / 2 = 2.5.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HazardsCsvCellTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name, opened_date) VALUES('North Yard', '2026-01-01')"
        )
        conn.execute(
            "INSERT INTO hazard_reports(report_id, kind, site_id,"
            " reported_date, reporter, location, description,"
            " immediate_action) VALUES('HZ-TAB', 'hazard', 1,"
            " '2027-01-08', ?, 'Bay 3', 'Tab reporter',"
            " 'Area taped off')",
            ("\t=1+1",),
        )
        conn.execute(
            "INSERT INTO hazard_reports(report_id, kind, site_id,"
            " reported_date, reporter, location, description,"
            " immediate_action) VALUES('HZ-NULL', 'hazard', 1,"
            " '2027-01-09', NULL, 'Bay 4', 'Null reporter', NULL)"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def test_tab_reporter_escaped_and_null_cells_empty(self):
        status, _h, body = self.c.request("GET", "/hazards.csv")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(
            rows,
            [
                [
                    "report_id",
                    "kind",
                    "site",
                    "reported_date",
                    "reporter",
                    "location",
                    "description",
                    "immediate_action",
                    "status",
                    "action_id",
                    "median_open_age_days",
                    "correction",
                ],
                [
                    "HZ-TAB",
                    "hazard",
                    "North Yard",
                    "2027-01-08",
                    "'\t=1+1",
                    "Bay 3",
                    "Tab reporter",
                    "Area taped off",
                    "open",
                    "",
                    "2.5",
                    "",
                ],
                [
                    "HZ-NULL",
                    "hazard",
                    "North Yard",
                    "2027-01-09",
                    "",
                    "Bay 4",
                    "Null reporter",
                    "",
                    "open",
                    "",
                    "2.5",
                    "",
                ],
            ],
        )
