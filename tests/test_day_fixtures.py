"""Walk the clean fixtures and match the expected totals exactly."""

import os
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from siteward import forms as formlib
from siteward import importing, rules, store

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "fixtures" / "clean"
DIRTY = ROOT / "fixtures" / "dirty"


class FixtureDayTests(unittest.TestCase):
    def test_worked_examples_use_latin_names(self):
        for directory in (
            "clean",
            "dirty",
            "quarter",
            "inspection-plan",
            "owner-report",
            "training-permits",
        ):
            for path in (ROOT / "fixtures" / directory).glob("*.csv"):
                self.assertTrue(path.read_bytes().decode("utf-8-sig").isascii(), path)
        for path in (
            CLEAN / "roster.csv",
            ROOT / "fixtures/quarter/roster-january.csv",
        ):
            self.assertIn(",Adrian Bell,", path.read_text(encoding="utf-8"))

    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.conn = store.connect(self.db)
        for name in ("Riverside Tower", "North Depot"):
            self.conn.execute("INSERT INTO sites(name) VALUES(?)", (name,))
        self.sites = {
            r["name"]: r["id"] for r in self.conn.execute("SELECT * FROM sites")
        }
        roster = (CLEAN / "roster.csv").read_text(encoding="utf-8")
        rows, errors, _d = importing.parse_roster(
            roster, site_names=set(self.sites), slash_format="DMY"
        )
        self.assertEqual(errors, [])
        added, _u, _n, _c = store.import_roster_rows(self.conn, rows)
        self.assertEqual(added, 40)
        hours = (CLEAN / "hours.csv").read_text(encoding="utf-8")
        rows, errors, _d = importing.parse_hours(
            hours,
            site_names=set(self.sites),
            employee_ids={f"E{i:03d}" for i in range(1, 41)},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        self.assertEqual(errors, [])
        count, _c = store.import_hours_rows(self.conn, rows)
        self.assertEqual(count, 480)
        self._incidents()

    def tearDown(self):
        self.conn.close()
        os.unlink(self.db)

    def _add_case(
        self, employee, site, date, description, case_type, **decision_kwargs
    ):
        worker = self.conn.execute(
            "SELECT * FROM workers WHERE employee_id=?", (employee,)
        ).fetchone()
        decision = rules.decide(new_case=True, work_related=True, **decision_kwargs)
        case_number = ""
        if decision.recordable:
            case_number = store.next_case_number(
                self.conn, self.sites[site], int(date[:4])
            )
        self.conn.execute(
            "INSERT INTO incidents(case_number,worker_employee_id,"
            "employee_name,job_title,site_id,incident_date,description,"
            "case_type,decided,new_case,work_related,recordable,outcome,"
            "decision_reasons,days_away,restricted,restriction_days,"
            "medical_beyond_first_aid,special_criterion,date_of_birth,"
            "hire_date,sex) VALUES(?,?,?,?,?,?,?,?,1,1,1,?,?,?,?,?,?,?,?,?,?,?)",
            (
                case_number,
                employee,
                worker["full_name"],
                worker["job_title"],
                self.sites[site],
                date,
                description,
                case_type,
                1 if decision.recordable else 0,
                decision.outcome,
                "\n".join(decision.reasons),
                decision_kwargs.get("days_away", 0),
                1 if decision_kwargs.get("restricted") else 0,
                decision_kwargs.get("restriction_days", 0),
                1 if decision_kwargs.get("medical_beyond_first_aid") else 0,
                decision_kwargs.get("special_criterion", ""),
                worker["date_of_birth"],
                worker["hire_date"],
                worker["sex"],
            ),
        )
        return decision

    def _incidents(self):
        # The six clean-fixture cases with their expected decisions.
        d = self._add_case(
            "E005",
            "Riverside Tower",
            "2026-01-14",
            "Laceration, left index finger",
            "injury",
        )
        self.assertFalse(d.recordable)  # first aid only
        d = self._add_case(
            "E002",
            "Riverside Tower",
            "2026-02-03",
            "Sprained right ankle",
            "injury",
            days_away=5,
            restricted=True,
            restriction_days=3,
        )
        self.assertEqual(d.outcome, "H")
        d = self._add_case(
            "E007",
            "Riverside Tower",
            "2026-02-18",
            "Laceration requiring sutures",
            "injury",
            medical_beyond_first_aid=True,
        )
        self.assertEqual(d.outcome, "J")
        d = self._add_case(
            "E028",
            "North Depot",
            "2026-03-09",
            "Back strain",
            "injury",
            restricted=True,
            restriction_days=4,
        )
        self.assertEqual(d.outcome, "I")
        decision = rules.decide(
            new_case=True,
            work_related=False,
            work_related_exception="motor_vehicle",
            medical_beyond_first_aid=True,
        )
        self.assertFalse(decision.recordable)
        d = self._add_case(
            "E012",
            "Riverside Tower",
            "2026-11-06",
            "Occupational hearing loss",
            "hearing_loss",
            special_criterion="hearing_loss",
        )
        self.assertEqual(d.outcome, "J")

    def rates(self, start, end, site=None):
        site_id = self.sites[site] if site else None
        cases = store.recordable_cases(self.conn, start, end, site_id)
        hours = store.hours_total(self.conn, start, end, site_id)
        dart = sum(1 for c in cases if c["outcome"] in ("H", "I"))
        trir = rules.incidence_rate(len(cases), hours)
        dart_rate = rules.incidence_rate(dart, hours)
        return hours, len(cases), f"{trir:.2f}", f"{dart_rate:.2f}"

    def test_hand_calculated_hours_and_rates(self):
        self.assertEqual(
            self.rates("2026-01-01", "2026-12-31"), (Decimal(76800), 4, "10.42", "5.21")
        )
        self.assertEqual(
            self.rates("2026-01-01", "2026-12-31", "Riverside Tower"),
            (Decimal(46088), 3, "13.02", "4.34"),
        )
        self.assertEqual(
            self.rates("2026-01-01", "2026-12-31", "North Depot"),
            (Decimal(30712), 1, "6.51", "6.51"),
        )
        self.assertEqual(
            self.rates("2026-02-01", "2026-02-28"), (Decimal(6392), 2, "62.58", "31.29")
        )
        self.assertEqual(
            self.rates("2026-02-01", "2026-02-28", "Riverside Tower"),
            (Decimal(3832), 2, "104.38", "52.19"),
        )
        self.assertEqual(
            self.rates("2026-03-01", "2026-03-31", "North Depot"),
            (Decimal(2544), 1, "78.62", "78.62"),
        )
        self.assertEqual(
            self.rates("2026-11-01", "2026-11-30", "Riverside Tower"),
            (Decimal(3840), 1, "52.08", "0.00"),
        )

    def test_hand_calculated_300a_totals_and_case_numbers(self):
        riverside = store.recordable_cases(
            self.conn, "2026-01-01", "2026-12-31", self.sites["Riverside Tower"]
        )
        self.assertEqual(
            [c["case_number"] for c in riverside], ["2026-01", "2026-02", "2026-03"]
        )
        totals = formlib.summary_totals(riverside)
        self.assertEqual(
            {k: totals[k] for k in "GHIJKL"},
            {"G": 0, "H": 1, "I": 0, "J": 2, "K": 5, "L": 3},
        )
        self.assertEqual((totals["M1"], totals["M5"]), (2, 1))
        north = store.recordable_cases(
            self.conn, "2026-01-01", "2026-12-31", self.sites["North Depot"]
        )
        self.assertEqual([c["case_number"] for c in north], ["2026-01"])
        totals = formlib.summary_totals(north)
        self.assertEqual(
            {k: totals[k] for k in "GHIJKL"},
            {"G": 0, "H": 0, "I": 1, "J": 0, "K": 0, "L": 4},
        )
        self.assertEqual(totals["M1"], 1)

    def test_dirty_roster_errors_by_line(self):
        text = (DIRTY / "roster.csv").read_text(encoding="utf-8")
        rows, errors, _d = importing.parse_roster(
            text, site_names=set(self.sites), slash_format="DMY"
        )
        self.assertEqual([r["line"] for r in rows], [2, 11])
        joined = "\n".join(errors)
        for line in (3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14):
            self.assertIn(f"Line {line}:", joined)

    def test_dirty_hours_errors_by_line(self):
        text = (DIRTY / "hours.csv").read_text(encoding="utf-8")
        rows, errors, _d = importing.parse_hours(
            text,
            site_names=set(self.sites),
            employee_ids={f"E{i:03d}" for i in range(1, 41)},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        self.assertEqual([r["line"] for r in rows], [2, 11, 13])
        joined = "\n".join(errors)
        for line in (3, 4, 5, 6, 7, 8, 9, 10, 12):
            self.assertIn(f"Line {line}:", joined)


if __name__ == "__main__":
    unittest.main()
