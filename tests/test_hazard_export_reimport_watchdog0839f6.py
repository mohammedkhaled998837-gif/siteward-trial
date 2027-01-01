"""The hazard export re-imports into an empty register.

Hand calculation (today 2027-01-11, site Alpha0839F6 opened
2026-12-01, empty register):
- Export-shaped file: HZ-0839A hazard open 2027-01-08 and
  HZ-0839B near_miss withdrawn 2027-01-07 with correction
  "withdrawn 2027-01-09: duplicate of HZ-0839A" import as
  2 rows: live 1 (hazard 1, near_miss 0, open 1, converted 0),
  withdrawn 1, B's reason naming the duplicate and its
  correction history holding that one entry.
- Adding HZ-0839C converted with action_id 7 refuses the
  whole file (0 imported, naming HZ-0839C); total stays 2.
- Plain import header still works: HZ-0839D hazard
  2027-01-10 makes live 2, total 3.
- Status "closed" is refused by line; total stays 3.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

EXPORT_HEADER = (
    "report_id,kind,site,reported_date,reporter,location,"
    "description,immediate_action,status,action_id,"
    "median_open_age_days,correction\n"
)
PLAIN_HEADER = (
    "report_id,kind,site,reported_date,reporter,location,description,immediate_action\n"
)
ROW_A = (
    "HZ-0839A,hazard,Alpha0839F6,2027-01-08,Mona0839F6,Bay 3,"
    "Guard rail missing,Area taped off,open,,3.00,\n"
)
ROW_B = (
    "HZ-0839B,near_miss,Alpha0839F6,2027-01-07,Omar0839F6,Bay 4,"
    "Load swung over walkway,Load lowered,withdrawn,,3.00,"
    "withdrawn 2027-01-09: duplicate of HZ-0839A\n"
)


class HazardExportReimportTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name, opened_date) VALUES('Alpha0839F6', '2026-12-01')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def import_file(self, text):
        return self.c.post(
            "/hazards/import",
            {"encoding": "utf-8"},
            files={"file": ("hazards.csv", text.encode())},
        )

    def test_export_reimports_open_and_withdrawn(self):
        status, _h, body = self.import_file(EXPORT_HEADER + ROW_A + ROW_B)
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertIn("2 imported", body)
        self.assertEqual(
            self.sql(
                "SELECT kind, COUNT(*) FROM hazard_reports "
                "WHERE withdrawn=0 GROUP BY kind"
            ),
            [("hazard", 1)],
        )
        self.assertEqual(
            self.sql(
                "SELECT withdrawn, withdraw_reason FROM hazard_reports "
                "WHERE report_id='HZ-0839B'"
            ),
            [(1, "duplicate of HZ-0839A")],
        )
        self.assertEqual(
            self.sql(
                "SELECT a.event, a.event_date, a.detail FROM audit_log a "
                "JOIN hazard_reports h ON h.id=CAST(a.entity_id AS INTEGER) "
                "WHERE a.entity='hazard_report' "
                "AND h.report_id='HZ-0839B' "
                "AND a.event IN ('corrected','withdrawn','restored')"
            ),
            [("withdrawn", "2027-01-09", "duplicate of HZ-0839A")],
        )
        status, _h, body = self.c.request("GET", "/hazards")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("1 live report(s)", body)
        self.assertIn("1 withdrawn", body)

        # A converted row's linked action is not in the file:
        # the whole file is refused, never imported as open.
        row_c = (
            "HZ-0839C,hazard,Alpha0839F6,2027-01-08,Sara0839F6,Bay 5,"
            "Cable across walkway,Cable moved,converted,7,3.00,\n"
        )
        status, _h, body = self.import_file(EXPORT_HEADER + row_c)
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertIn("0 imported", body)
        self.assertIn("HZ-0839C", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hazard_reports"), [(2,)])

        # Plain import header still imports as before.
        row_d = (
            "HZ-0839D,hazard,Alpha0839F6,2027-01-10,Layla0839F6,Bay 6,"
            "Oil on steps,Steps cleaned\n"
        )
        status, _h, body = self.import_file(PLAIN_HEADER + row_d)
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertIn("1 imported", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=0"),
            [(2,)],
        )

        # A status the export never writes is refused by line.
        row_e = (
            "HZ-0839E,hazard,Alpha0839F6,2027-01-10,Nadia0839F6,Bay 7,"
            "Loose handrail,Rail secured,closed,,3.00,\n"
        )
        status, _h, body = self.import_file(EXPORT_HEADER + row_e)
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertIn("Line 2", body)
        self.assertIn("closed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hazard_reports"), [(3,)])


if __name__ == "__main__":
    unittest.main()
