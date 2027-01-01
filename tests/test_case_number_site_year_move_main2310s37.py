"""A numbered case moved to another establishment, or corrected
across a year boundary, takes the destination log's next number.

Hand numbers: Beta case 2027-01-05 = Beta 2027-01; Alpha case
2027-01-06 = Alpha 2027-01. Moving the Alpha case to Beta must
renumber it 2027-02, so Beta's 2027 log holds {2027-01, 2027-02}
and Alpha's holds none. Year correction: Alpha case typed
2026-12-31 = 2026-01 beside an Alpha 2027-01-03 case = 2027-01;
correcting the first to 2027-01-02 renumbers it 2027-02. A
same-site same-year edit keeps its number.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class CaseNumberMove(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CoMove2310s37",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MgrMove2310s37",
                "safety_manager_since": "2026-01-01",
            },
        )
        for name in ("Alpha2310s37", "Beta2310s37"):
            s, _h, b = self.c.post(
                "/sites", dict(SITE_ANSWERS, name=name, opened_date="2026-12-01")
            )
            self.assertTrue(str(s).startswith("303"), (s, b))
        self.base = {
            "site_id": "1",
            "incident_date": "2027-01-06",
            "learned_date": "2027-01-06",
            "description": "cut move2310s37",
            "new_case": "1",
            "work_related": "1",
            "medical_beyond_first_aid": "1",
            "days_away": "0",
            "restriction_days": "0",
            "case_type": "injury",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, name, **over):
        fields = dict(self.base, employee_name=name, **over)
        s, _h, b = self.c.post("/incidents/new", fields)
        self.assertTrue(str(s).startswith("303"), (s, b))
        return self.rows()[-1]

    def rows(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        out = conn.execute("SELECT * FROM incidents ORDER BY id").fetchall()
        conn.close()
        return out

    def audit_text(self):
        conn = sqlite3.connect(self.db)
        out = " ".join(
            r[0]
            for r in conn.execute(
                "SELECT detail FROM audit_log WHERE entity='incident'"
            )
        )
        conn.close()
        return out

    def edit(self, row, **over):
        fields = dict(
            self.base,
            employee_name=row["employee_name"],
            site_id=str(row["site_id"]),
            incident_date=row["incident_date"],
            learned_date=row["learned_date"],
            description=row["description"],
        )
        fields.update(over)
        s, _h, b = self.c.post(f"/incidents/{row['id']}/edit", fields)
        self.assertTrue(str(s).startswith("303"), (s, b))

    def test_site_move_renumbers_on_destination_log(self):
        beta = self.add(
            "BetaWorker2310s37",
            site_id="2",
            incident_date="2027-01-05",
            learned_date="2027-01-05",
            description="beta cut move2310s37",
        )
        alpha = self.add("AlphaWorker2310s37")
        self.assertEqual(beta["case_number"], "2027-01")
        self.assertEqual(alpha["case_number"], "2027-01")
        self.edit(alpha, site_id="2")
        rows = {r["id"]: r for r in self.rows()}
        self.assertEqual(rows[beta["id"]]["case_number"], "2027-01")
        self.assertEqual(rows[alpha["id"]]["site_id"], 2)
        self.assertEqual(rows[alpha["id"]]["case_number"], "2027-02")
        beta_numbers = sorted(
            r["case_number"] for r in rows.values() if r["site_id"] == 2
        )
        self.assertEqual(beta_numbers, ["2027-01", "2027-02"])
        self.assertIn("2027-01 -> 2027-02", self.audit_text())

    def test_year_correction_renumbers_on_new_year_log(self):
        typed = self.add(
            "YearWorker2310s37",
            incident_date="2026-12-31",
            learned_date="2026-12-31",
            description="year cut move2310s37",
        )
        standing = self.add(
            "StandingWorker2310s37",
            incident_date="2027-01-03",
            learned_date="2027-01-03",
            description="standing cut move2310s37",
        )
        self.assertEqual(typed["case_number"], "2026-01")
        self.assertEqual(standing["case_number"], "2027-01")
        self.edit(typed, incident_date="2027-01-02", learned_date="2027-01-02")
        rows = {r["id"]: r for r in self.rows()}
        self.assertEqual(rows[typed["id"]]["case_number"], "2027-02")
        self.assertEqual(rows[standing["id"]]["case_number"], "2027-01")
        self.assertIn("2026-01 -> 2027-02", self.audit_text())

    def test_same_site_same_year_edit_keeps_number(self):
        row = self.add("KeepWorker2310s37")
        self.assertEqual(row["case_number"], "2027-01")
        self.edit(row, description="cut corrected move2310s37")
        self.assertEqual(self.rows()[0]["case_number"], "2027-01")


if __name__ == "__main__":
    unittest.main()
