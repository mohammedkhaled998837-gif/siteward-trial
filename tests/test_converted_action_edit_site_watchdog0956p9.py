"""A converted corrective action cannot be edited onto another site.

Hand calc (today 2027-01-11): Alpha0956P9 and Beta0956P9 both opened
2026-12-01. Four converted actions (drill finding, hazard report,
committee decision, exposure sample), sources dated 2027-01-06 at
Alpha, actions due 2027-01-20 owner Mona0956P9 at Alpha. Editing each
action to Beta is refused naming the source and both sites; actions
stay Alpha 4, Beta 0. Editing the drill action's owner to Omar0956P9
at Alpha stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ConvertedActionEditSiteTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Alpha0956P9", "Beta0956P9"):
            status, _h, body = self.c.post(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 River Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
            self.assertTrue(status.startswith("303"), (status, body))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO emergency_drills(id,drill_id,site_id,drill_date,kind,"
            "conducted_by,scenario,assembly_point,evacuation_seconds,"
            "expected_headcount,accounted_headcount,cadence_days) VALUES"
            "(1,'DR0956P9',1,'2027-01-06','fire','Mona0956P9','alarm',"
            "'gate',120,10,10,90)"
        )
        conn.execute(
            "INSERT INTO drill_findings(id,drill_id,finding,owner,due_date,"
            "action_id) VALUES(1,1,'Blocked exit0956P9','Mona0956P9',"
            "'2027-01-20',1)"
        )
        conn.execute(
            "INSERT INTO hazard_reports(id,report_id,kind,site_id,"
            "reported_date,location,description,action_id) VALUES"
            "(1,'HZ0956P9','hazard',1,'2027-01-06','bay','Unguarded0956P9',2)"
        )
        conn.execute(
            "INSERT INTO committee_meetings(id,meeting_id,site_id,"
            "meeting_date,chair,cadence_days) VALUES"
            "(1,'CM0956P9',1,'2027-01-06','Mona0956P9',30)"
        )
        conn.execute(
            "INSERT INTO committee_decisions(id,meeting_id,decision,owner,"
            "due_date,action_id) VALUES(1,1,'Fix rail0956P9','Mona0956P9',"
            "'2027-01-20',3)"
        )
        conn.execute(
            "INSERT INTO exposure_samples(id,sample_id,site_id,agent,"
            "task_area,sampled_date,sampled_by,worker_or_area,"
            "measured_value,unit,limit_value,limit_basis,averaging_period,"
            "action_id) VALUES(1,'EX0956P9',1,'dust','bay','2027-01-06',"
            "'Mona0956P9','bay','9','mg','5','site','8h',4)"
        )
        for action_id, link in (
            (1, "drill_finding_id"),
            (2, "hazard_report_id"),
            (3, "committee_decision_id"),
            (4, "exposure_sample_id"),
        ):
            conn.execute(
                "INSERT INTO actions(id,title,site_id,owner,due_date,"
                f"{link},created_date) VALUES(?,?,?,?,?,1,'2027-01-06')",
                (
                    action_id,
                    f"Converted0956P9 {action_id}",
                    1,
                    "Mona0956P9",
                    "2027-01-20",
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sites_of_actions(self) -> list[tuple[int, str]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT site_id, owner FROM actions ORDER BY id").fetchall()
        conn.close()
        return [(int(a), str(b)) for a, b in rows]

    def test_edit_onto_other_site_refused_for_every_converted_link(self) -> None:
        for action_id, noun in (
            (1, "Drill"),
            (2, "Hazard report"),
            (3, "Committee"),
            (4, "Exposure sample"),
        ):
            status, _h, body = self.c.post(
                f"/actions/{action_id}/edit",
                {
                    "title": f"Converted0956P9 {action_id}",
                    "description": "",
                    "site_id": "2",
                    "owner": "Mona0956P9",
                    "due_date": "2027-01-20",
                },
            )
            self.assertFalse(status.startswith("303"), (action_id, status, body))
            self.assertIn(noun, body)
            self.assertIn("Alpha0956P9", body)
            self.assertIn("Beta0956P9", body)
        self.assertEqual(self.sites_of_actions(), [(1, "Mona0956P9")] * 4)

    def test_same_site_owner_edit_stands(self) -> None:
        status, _h, body = self.c.post(
            "/actions/1/edit",
            {
                "title": "Converted0956P9 1",
                "description": "",
                "site_id": "1",
                "owner": "Omar0956P9",
                "due_date": "2027-01-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sites_of_actions(),
            [(1, "Omar0956P9")] + [(1, "Mona0956P9")] * 3,
        )


if __name__ == "__main__":
    unittest.main()
