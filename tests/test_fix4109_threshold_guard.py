"""Stored lift threshold with a huge exponent (sheet 4109).

Entry from the screen refuses a threshold above 100, so a value
like 1E+30 can only be stored by editing the database directly.
The lift detail page must still open and print that stored
threshold as entered, never raise while formatting it and never
round it into a different threshold. Hand check: quantizing
1E+30 to two places needs 33 significant digits, more than the
default decimal context precision of 28, so a bare quantize
raises InvalidOperation instead of printing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Fix4109ThresholdGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha4109','2026-01-01')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def insert_plan(self, pk: int, plan_id: str, threshold: str) -> None:
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO lift_plans(id,plan_id,site_id,crane,"
            "load_description,load_weight,weight_unit,weight_source,"
            "radius,radius_unit,chart_capacity,"
            "critical_threshold_percent,operator,planned_date) "
            "VALUES(?,?,1,'Crane4109','Beam4109','30','t','calc',"
            "'10','m','40',?,'Op4109','2026-12-20')",
            (pk, plan_id, threshold),
        )
        conn.commit()
        conn.close()

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_huge_exponent_stored_threshold_prints_as_entered(self) -> None:
        self.insert_plan(1, "LP-4109", "1E+30")
        body = self.get_ok("/lifts/1")
        self.assertIn("Critical threshold: 1E+30% as entered", body)

    def test_normal_thresholds_unchanged(self) -> None:
        # Guards: 75 prints 75.00, 75.555 prints as entered.
        self.insert_plan(1, "LP-4110", "75")
        self.insert_plan(2, "LP-4111", "75.555")
        self.assertIn("Critical threshold: 75.00% as entered", self.get_ok("/lifts/1"))
        self.assertIn("Critical threshold: 75.555% as entered", self.get_ok("/lifts/2"))


if __name__ == "__main__":
    unittest.main()
