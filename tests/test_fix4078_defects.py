"""Week-trial 4078 defects, hand calculations first.

1. Percents keep two decimals (75 stays 75.00): toolbox present
   3 of 4 = 75.00%; exposure 37.5 against entered limit 50 =
   75.00% of limit (37.5*100/50); lift threshold entered 75
   prints 75.00%, while 75.555 prints as entered (rounding it
   would change the manager's threshold).
2. Hours board share: part 0 of total 40 = 0.00%, not
   undefined; part 0 of total 0 stays undefined.
3. Inspection observation with a linked corrective action
   (open, then closed) no longer says it needs an owner and
   no longer invites creating another action; an observation
   with no action still does both.
4. Home overdue list names a near-miss-converted action's
   source report, not "Entered directly".
5. Hours imported 2026-12-01..2026-12-31, report default
   period 2026-12-01..2026-12-30 (today 2026-12-30): the
   message names the existing hours period instead of saying
   no hours were imported / import hours first.
6. Correcting hours whose stored period dates are invalid
   (2026-13-01) is refused by name and nothing is saved,
   instead of silently skipping the caps and saving.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from typing import Any, cast

from siteward import store
from siteward.pages.boards_common import exact_share_text
from siteward.pages.common import Row
from siteward.pages.exposure_io import _percent
from siteward.pages.toolbox import ToolboxMixin
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Fix4078Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha4078','2026-01-01')"
        )
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(2,'Empty4078','2026-01-01')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def insert(self, query: str, params: tuple[object, ...] = ()) -> None:
        conn = sqlite3.connect(self.db)
        conn.execute(query, params)
        conn.commit()
        conn.close()

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test1_percents_two_decimals(self) -> None:
        rows = cast(
            "list[Row]",
            [{"present": 1}, {"present": 1}, {"present": 1}, {"present": 0}],
        )
        self.assertEqual(ToolboxMixin._summary(rows), (3, 1, "75.00%"))
        row = cast(Row, {"measured_value": "37.5", "limit_value": "50", "withdrawn": 0})
        self.assertEqual(_percent(row), Decimal("75.00"))
        self.assertEqual(str(_percent(row)), "75.00")
        # Lift threshold entered 75 prints 75.00%; 75.555 as entered.
        for pk, plan_id, threshold in ((1, "LP-4078", "75"), (2, "LP-4079", "75.555")):
            self.insert(
                "INSERT INTO lift_plans(id,plan_id,site_id,crane,"
                "load_description,load_weight,weight_unit,weight_source,"
                "radius,radius_unit,chart_capacity,"
                "critical_threshold_percent,operator,planned_date) "
                "VALUES(?,?,1,'Crane4078','Beam4078','30','t','calc',"
                "'10','m','40',?,'Op4078','2026-12-20')",
                (pk, plan_id, threshold),
            )
        body = self.get_ok("/lifts/1")
        self.assertIn("Critical threshold: 75.00% as entered", body)
        body = self.get_ok("/lifts/2")
        self.assertIn("Critical threshold: 75.555% as entered", body)

    def test2_hours_board_zero_share(self) -> None:
        self.assertEqual(exact_share_text(Decimal(0), Decimal(40)), "0.00%")
        self.assertEqual(exact_share_text(Decimal(0), Decimal(0)), "undefined")
        self.insert(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W4078',1,'2026-12-01','2026-12-05','40')"
        )
        body = self.get_ok("/hours-board?asof=2026-12-10")
        self.assertIn("Empty4078", body)
        self.assertIn("0.00%", body)
        status, _h, raw = self.c.request("GET", "/hours-board.csv?asof=2026-12-10")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Empty4078,0,0,0,0.00%", raw)

    def test3_observation_banner_reflects_linked_action(self) -> None:
        self.insert(
            "INSERT INTO inspections(id,site_id,inspection_date,inspector,"
            "area,status,round_id) VALUES(1,1,'2026-12-10','Insp4078',"
            "'Deck','done',1)"
        )
        self.insert(
            "INSERT INTO observations(id,inspection_id,site_id,observed_date,"
            "observer,location,severity,description,status) "
            "VALUES(1,1,1,'2026-12-10','Insp4078','Bay','high',"
            "'Guardrail missing4078','open')"
        )
        self.insert(
            "INSERT INTO observations(id,inspection_id,site_id,observed_date,"
            "observer,location,severity,description,status) "
            "VALUES(2,1,1,'2026-12-10','Insp4078','Bay','low',"
            "'Sign faded4078','open')"
        )
        body = self.get_ok("/inspections/1")
        self.assertIn("2 observation(s) below need an owner", body)
        self.assertIn("/actions/new?observation_id=1", body)
        # Create the corrective action for observation 1.
        self.insert(
            "INSERT INTO actions(id,title,site_id,owner,due_date,status,"
            "observation_id,created_date) VALUES(1,'Fit guardrail4078',1,"
            "'Nadia4078','2026-12-20','open',1,'2026-12-11')"
        )
        body = self.get_ok("/inspections/1")
        self.assertIn("1 observation(s) below need an owner", body)
        self.assertNotIn("/actions/new?observation_id=1", body)
        self.assertIn("/actions/new?observation_id=2", body)
        self.assertIn("Fit guardrail4078", body)
        self.assertIn("Nadia4078", body)
        # Closing the action does not resurrect the invitation.
        self.insert(
            "UPDATE actions SET status='closed',closed_date='2026-12-19',"
            "verified_by='Vera4078' WHERE id=1"
        )
        body = self.get_ok("/inspections/1")
        self.assertIn("1 observation(s) below need an owner", body)
        self.assertNotIn("/actions/new?observation_id=1", body)
        self.assertIn("closed", body)

    def test4_home_overdue_near_miss_source(self) -> None:
        self.insert(
            "INSERT INTO hazard_reports(id,report_id,kind,site_id,"
            "reported_date,reporter,location,description,immediate_action) "
            "VALUES(1,'NM-4078','near_miss',1,'2026-12-10','R4078','Bay',"
            "'Load swung4078','Taped off')"
        )
        self.insert(
            "INSERT INTO actions(id,title,site_id,owner,due_date,status,"
            "hazard_report_id,created_date) VALUES(1,'Re-rig4078',1,"
            "'Nadia4078','2026-12-20','open',1,'2026-12-11')"
        )
        self.insert("UPDATE hazard_reports SET action_id=1 WHERE id=1")
        body = self.get_ok("/")
        self.assertIn("Re-rig4078", body)
        self.assertIn("NM-4078", body)
        self.assertNotIn("Entered directly", body)

    def test5_month_report_names_existing_hours_period(self) -> None:
        self.insert(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W4078',1,'2026-12-01','2026-12-31','160')"
        )
        body = self.get_ok("/reports")
        self.assertIn("2026-12-01 to 2026-12-30", body)
        self.assertIn("2026-12-01 to 2026-12-31", body)
        self.assertNotIn("No hours imported", body)
        self.assertNotIn("Import hours first", body)

    def test5b_month_report_no_hours_at_all_still_says_import(self) -> None:
        body = self.get_ok("/reports")
        self.assertIn("No hours imported", body)
        self.assertIn("Import hours first", body)

    def test6_correct_hours_invalid_stored_period_refused(self) -> None:
        self.insert(
            "INSERT INTO hours_entries(id,employee_id,site_id,period_start,"
            "period_end,hours) VALUES(1,'W4078',1,'2026-13-01',"
            "'2026-13-31','40')"
        )
        status, _h, body = self.c.post("/hours/1/edit", {"hours": "99999"})
        self.assertNotIn("303", status[:3], (status, body[-400:]))
        self.assertIn("2026-13-01", body)
        self.assertIn("Nothing changed", body)
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE id=1"), [("40",)]
        )
        # Reversed stored period is named too, not silently uncapped.
        self.insert(
            "INSERT INTO hours_entries(id,employee_id,site_id,period_start,"
            "period_end,hours) VALUES(2,'W4079',1,'2026-12-31',"
            "'2026-12-01','40')"
        )
        status, _h, body = self.c.post("/hours/2/edit", {"hours": "99999"})
        self.assertIn("2026-12-31", body)
        self.assertIn("Nothing changed", body)
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE id=2"), [("40",)]
        )


if __name__ == "__main__":
    unittest.main()
