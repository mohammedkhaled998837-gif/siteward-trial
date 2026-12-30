"""Agreed five in one week across two sites; counts must not leak.

Hand calculation is in the task sheet; in short: Alpha has workers
A1/A2, Beta B1/B2/B3. Hazards live 3 (Alpha 2, Beta 1) open 2
converted 1; toolbox Alpha 1 of 2 present, Beta 2 of 3; Alpha harness
assignable while Beta ladder failed and refused; Alpha JHA signed
2 steps, Beta draft 1 step; same chemical identifier at both sites,
SDS missing 1 until Beta's is removed, then 0 with Alpha still
present.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    "A1,Ann Alpha3062,Fitter,Alpha3062,2027-01-04,2001-07-08,F,employee,yes\n"
    "A2,Amy Alpha3062,Fitter,Alpha3062,2027-01-04,2001-07-08,F,employee,yes\n"
    "B1,Bob Beta3062,Fitter,Beta3062,2027-01-04,2001-07-08,M,employee,yes\n"
    "B2,Ben Beta3062,Fitter,Beta3062,2027-01-04,2001-07-08,M,employee,yes\n"
    "B3,Bea Beta3062,Fitter,Beta3062,2027-01-04,2001-07-08,F,employee,yes\n"
)


def site_fields(name):
    return {
        "name": name,
        "street_address": "9 Dock Rd",
        "city": "Springfield",
        "state": "IL",
        "zip": "62701",
        "naics_code": "236220",
        "ein_number": "123456789",
        "size_code": "21",
        "establishment_type": "1",
        "opened_date": "2027-01-04",
        "expected_duration": "one_year_or_longer",
        "log_arrangement": "own_log",
        "is_establishment": "1",
    }


class WeekFiveSites3062Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields=None, files=None):
        status, _h, body = self.c.post(path, fields or {}, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return body

    def get_ok(self, path):
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return body

    def test_five_across_two_sites(self):
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Two Sites3062 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina3062",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok("/sites", site_fields("Alpha3062"))
        self.post_ok("/sites", site_fields("Beta3062"))
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster3062.csv", ROSTER.encode())},
        )
        wid = {
            row[1]: row[0] for row in self.sql("SELECT id, employee_id FROM workers")
        }
        self.assertEqual(len(wid), 5)

        # 1. Hazards: Alpha near miss converted + hazard open; Beta
        # hazard open. Live 3, open 2, converted 1; Alpha 2, Beta 1.
        for report_id, kind, site_id in (
            ("NM-A3062", "near_miss", "1"),
            ("HZ-A3062", "hazard", "1"),
            ("HZ-B3062", "hazard", "2"),
        ):
            self.post_ok(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": kind,
                    "site_id": site_id,
                    "reported_date": "2027-01-07",
                    "reporter": "",
                    "location": "Bay3062",
                    "description": f"Report {report_id}",
                    "immediate_action": "Stopped3062",
                },
            )
        nm_id = self.sql("SELECT id FROM hazard_reports WHERE report_id='NM-A3062'")[0][
            0
        ]
        self.post_ok(
            f"/hazards/{nm_id}/convert",
            {"title": "Fix Alpha3062", "owner": "Nadia3062", "due_date": "2027-01-15"},
        )
        self.assertEqual(
            self.sql(
                "SELECT site_id, COUNT(*) FROM hazard_reports"
                " WHERE withdrawn=0 GROUP BY site_id ORDER BY site_id"
            ),
            [(1, 2), (2, 1)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=0"
                " AND action_id IS NULL"
            ),
            [(2,)],
        )
        self.assertEqual(self.sql("SELECT site_id FROM actions"), [(1,)])
        body = self.get_ok("/hazards")
        self.assertIn("3 live report(s)", body)
        self.assertIn("Alpha3062", body)
        self.assertIn("Beta3062", body)

        # 2. Toolbox: Alpha roster is A1/A2 only; Beta roster B1..B3.
        self.post_ok(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-06",
                "topic": "Alpha guarding3062",
                "presenter": "Dina3062",
                "notes": "",
                f"attendee_{wid['A1']}": "1",
            },
        )
        self.post_ok(
            "/toolbox",
            {
                "site_id": "2",
                "talk_date": "2027-01-06",
                "topic": "Beta guarding3062",
                "presenter": "Dina3062",
                "notes": "",
                f"attendee_{wid['B1']}": "1",
                f"attendee_{wid['B2']}": "1",
            },
        )
        body = self.get_ok("/toolbox/1")
        self.assertIn("Present 1 of 2 (50.00%)", body)
        self.assertIn("Missing 1", body)
        self.assertNotIn("Bob Beta3062", body)
        # Same topic and date at the other site is a different talk.
        self.post_ok(
            "/toolbox",
            {
                "site_id": "2",
                "talk_date": "2027-01-06",
                "topic": "Alpha guarding3062",
                "presenter": "Dina3062",
                "notes": "",
                f"attendee_{wid['B3']}": "1",
            },
        )
        body = self.get_ok("/toolbox/2")
        self.assertIn("Present 2 of 3 (66.67%)", body)
        self.assertIn("Missing 1", body)
        self.assertNotIn("Ann Alpha3062", body)

        # 3. Equipment: Alpha harness passes/assigns; Beta ladder
        # fails and assignment is refused; Alpha stays assignable.
        self.post_ok(
            "/equipment",
            {
                "item_id": "H-A3062",
                "kind": "harness",
                "description": "blue",
                "site": "Alpha3062",
                "basis": "each_use",
                "interval_days": "",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "L-B3062",
                "kind": "ladder",
                "description": "long",
                "site": "Beta3062",
                "basis": "days",
                "interval_days": "7",
            },
        )
        harness = self.sql("SELECT id FROM equipment_items WHERE item_id='H-A3062'")[0][
            0
        ]
        ladder = self.sql("SELECT id FROM equipment_items WHERE item_id='L-B3062'")[0][
            0
        ]
        self.post_ok(
            f"/equipment/{harness}/inspect",
            {
                "inspection_date": "2027-01-05",
                "inspector": "Dina3062",
                "result": "pass",
                "notes": "",
            },
        )
        self.post_ok(
            f"/equipment/{ladder}/inspect",
            {
                "inspection_date": "2027-01-05",
                "inspector": "Dina3062",
                "result": "fail",
                "notes": "Cracked rung3062",
            },
        )
        _status, _h, body = self.c.post(
            f"/equipment/{ladder}/assign",
            {"employee_id": "B1", "assigned_date": "2027-01-06"},
        )
        self.assertIn("out of service", body.lower())
        self.post_ok(
            f"/equipment/{harness}/assign",
            {"employee_id": "A1", "assigned_date": "2027-01-05"},
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
            ),
            [(1,)],
        )

        # 4. JHA: Alpha signed 2 steps; Beta draft 1 step.
        for jha_id, site_id, steps in (
            ("JHA-A3062", "1", 2),
            ("JHA-B3062", "2", 1),
        ):
            self.post_ok(
                "/jha",
                {
                    "jha_id": jha_id,
                    "site_id": site_id,
                    "task": f"Task {jha_id}",
                    "location": "Bay3062",
                    "prepared_by": "Dina3062",
                    "prepared_date": "2027-01-04",
                    "review_due_date": "2027-04-04",
                },
            )
            pk = self.sql(
                "SELECT id FROM job_hazard_analyses WHERE jha_id=?", (jha_id,)
            )[0][0]
            for n in range(steps):
                self.post_ok(
                    f"/jha/{pk}",
                    {
                        "form": "add_step",
                        "step": f"Step {n} {jha_id}",
                        "hazard": f"Hazard {n} {jha_id}",
                        "control_kind": "engineering",
                        "controls": "Guard3062",
                        "responsible": "Nadia3062",
                    },
                )
            if site_id == "1":
                self.post_ok(
                    f"/jha/{pk}",
                    {
                        "form": "review",
                        "reviewer": "Vera3062",
                        "review_date": "2027-01-06",
                        "review_notes": "Walked",
                    },
                )
                self.post_ok(
                    f"/jha/{pk}",
                    {"form": "sign", "signer": "Dina3062", "sign_date": "2027-01-07"},
                )
            body = self.get_ok(f"/jha/{pk}.csv")
            self.assertEqual(len(body.strip().splitlines()), steps + 1)
            self.assertIn(jha_id, body)
        self.assertEqual(
            self.sql(
                "SELECT site_id, status FROM job_hazard_analyses ORDER BY site_id"
            ),
            [(1, "signed"), (2, "draft")],
        )

        # 5. Chemicals: same identifier at both sites; Alpha has SDS,
        # Beta does not. Present 2, SDS missing 1; remove Beta's ->
        # present 1 (Alpha), SDS missing 0.
        chem = {
            "product_identifier": "Solvent3062",
            "manufacturer": "Acme3062",
            "hazard_wording": "Flammable liquid",
            "work_area": "Store3062",
            "quantity": "5",
            "unit": "L",
        }
        self.post_ok(
            "/chemicals",
            dict(
                chem,
                site_id="1",
                sds_revision_date="2026-06-01",
                sds_accessible_at="Alpha office3062",
            ),
            files={"sds_file": ("solvent3062-sds.pdf", b"%PDF-1.4 sds3062")},
        )
        self.post_ok(
            "/chemicals",
            dict(chem, site_id="2", sds_revision_date="", sds_accessible_at=""),
        )
        body = self.get_ok("/chemicals")
        self.assertIn("SDS missing: 1", body)
        beta_chem = self.sql("SELECT id FROM chemicals WHERE site_id=2")[0][0]
        self.post_ok(
            f"/chemicals/{beta_chem}/remove",
            {"removed_date": "2027-01-09", "reason": "Returned3062"},
        )
        body = self.get_ok("/chemicals")
        self.assertIn("SDS missing: 0", body)
        self.assertEqual(
            self.sql(
                "SELECT site_id, COUNT(*) FROM chemicals"
                " WHERE status='present' GROUP BY site_id"
            ),
            [(1, 1)],
        )


if __name__ == "__main__":
    unittest.main()
