"""Cross-month hours are never silently counted whole in the start
month. Hand calculation: 2027-01-25 to 2027-02-07 is 14 days
(7 in January, 7 in February); 140 hours split by calendar days is
70 + 70. One recordable case in January over 70 hours is
200,000 / 70 = 2857.14. The allocation method is the user's
choice, written in the report; with no choice (or month-end
hours required) the cross-month period is flagged and unallocated
instead of guessed."""

import os
import sqlite3
import tempfile
import unittest
from decimal import Decimal

from siteward import importing, store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

JAN = ("2027-01-01", "2027-01-31")
FEB = ("2027-02-01", "2027-02-28")


class HoursAllocationTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.conn = store.connect(self.db)
        self.conn.execute("INSERT INTO sites(name) VALUES('Quay544')")
        self.site = self.conn.execute("SELECT id FROM sites").fetchone()[0]
        self.conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,"
            "period_start,period_end,hours) VALUES('',?,"
            "'2027-01-25','2027-02-07','140')",
            (self.site,),
        )
        self.conn.commit()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.db)

    def total(self, period):
        return store.hours_total(self.conn, period[0], period[1], self.site)

    def test_no_choice_flags_and_does_not_guess(self):
        self.assertEqual(self.total(JAN), Decimal(0))
        self.assertEqual(self.total(FEB), Decimal(0))
        breakdown = store.hours_breakdown(self.conn, JAN[0], JAN[1], self.site)
        self.assertEqual(len(breakdown["cross_month"]), 1)
        self.assertEqual(breakdown["cross_month"][0]["period_start"], "2027-01-25")
        # January share is 7 of 14 days: 70 of the 140 hours.
        self.assertEqual(breakdown["unallocated"], Decimal(70))
        self.assertEqual(breakdown["allocation"], "")

    def test_by_day_split_is_hand_calculated(self):
        store.set_setting(self.conn, "hours_allocation", "by_day")
        self.assertEqual(self.total(JAN), Decimal(70))
        self.assertEqual(self.total(FEB), Decimal(70))
        breakdown = store.hours_breakdown(self.conn, JAN[0], JAN[1], self.site)
        self.assertEqual(breakdown["unallocated"], Decimal(0))
        self.assertIn("calendar days", breakdown["allocation_label"])

    def test_period_start_is_explicit_user_choice(self):
        store.set_setting(self.conn, "hours_allocation", "period_start")
        self.assertEqual(self.total(JAN), Decimal(140))
        self.assertEqual(self.total(FEB), Decimal(0))

    def test_month_end_hours_required_unallocates_cross_month(self):
        store.set_setting(self.conn, "hours_allocation", "month_end")
        self.assertEqual(self.total(JAN), Decimal(0))
        breakdown = store.hours_breakdown(self.conn, JAN[0], JAN[1], self.site)
        # January share is 7 of 14 days: 70 of the 140 hours.
        self.assertEqual(breakdown["unallocated"], Decimal(70))

    def test_within_month_hours_count_under_every_choice(self):
        self.conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,"
            "period_start,period_end,hours) VALUES('',?,"
            "'2027-01-01','2027-01-24','240')",
            (self.site,),
        )
        self.conn.commit()
        for choice, expected in (
            ("", 240),
            ("month_end", 240),
            ("by_day", 310),
            ("period_start", 380),
        ):
            store.set_setting(self.conn, "hours_allocation", choice)
            self.assertEqual(self.total(JAN), Decimal(expected), choice)

    def test_import_rejects_cross_month_when_month_end_chosen(self):
        text = (
            "site,period_start,period_end,hours_worked\n"
            "Quay544,2027-01-25,2027-02-07,140\n"
        )
        rows, errors, _d = importing.parse_hours(
            text,
            site_names={"Quay544"},
            employee_ids=set(),
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
            allocation="month_end",
        )
        self.assertEqual(rows, [])
        self.assertTrue(
            any("crosses a month boundary" in e and "Line 2" in e for e in errors),
            errors,
        )
        rows, errors, _d = importing.parse_hours(
            text,
            site_names={"Quay544"},
            employee_ids=set(),
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
            allocation="by_day",
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)


class HoursAllocationReportTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alloc Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "hours_allocation": "by_day",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Quay544", opened_date="2027-01-01")
        )
        conn = sqlite3.connect(self.db)
        site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,"
            "period_start,period_end,hours) VALUES('',?,"
            "'2027-01-25','2027-02-07','140')",
            (site,),
        )
        conn.execute(
            "INSERT INTO incidents(case_number,employee_name,site_id,"
            "incident_date,description,case_type,decided,recordable,"
            "outcome) VALUES('2027-01','Worker One',?,"
            "'2027-01-26','case','injury',1,1,'J')",
            (site,),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_report_states_method_cross_month_and_rate(self):
        _s, _h, body = self.c.request(
            "GET", "/reports?site=all&start=2027-01-01&end=2027-01-31"
        )
        self.assertIn("cross-month", body.lower())
        self.assertIn("2027-01-25", body)
        self.assertIn("calendar days", body)
        # 1 case x 200,000 / 70 allocated hours = 2857.14
        self.assertIn("2857.14", body)


if __name__ == "__main__":
    unittest.main()
