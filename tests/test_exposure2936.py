"""Exposure monitoring register: measured value against the limit
the manager enters from the standard they cite, exceedance to
corrective action, lab CSV import, export, correct/withdraw.

Hand calculation first (today 2027-01-11):
- EX-1 silica 62 against entered limit 50 -> 124.00% of limit, over.
- EX-2 noise 88 against entered limit 90 -> 88*100/90 = 97.78%
  (two decimals), not over.
- EX-3 silica 50 against 50 -> 100.00%, at limit, not over.
- Live 3 = over 1 + at limit 1 + under 1.
- Convert EX-1: one action, linked both ways; reconvert refused;
  converting EX-2 (not over) refused; actions stay 1.
- Correct EX-2 measured 88 -> 92 with a reason: 102.22%, over
  becomes 2, and the old value stays in history.
- Withdraw EX-3: live 2. Restore: live 3.
- Import: a file with a duplicate id and a blank limit imports 0
  with both lines named; the corrected semicolon Windows-1256
  file imports 2 (Arabic agent name stored); the same file again
  imports 0. Export: header + one row per sample.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "sample_id;site;agent;task_area;sampled_date;sampled_by;"
    "worker_or_area;measured_value;unit;limit_value;limit_basis;"
    "averaging_period;notes"
)


class Exposure2936Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2936",
                "street_address": "9 Dock Rd",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, **over: str) -> None:
        fields = {
            "sample_id": "EX-1",
            "site_id": "1",
            "agent": "Respirable crystalline silica",
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-06",
            "sampled_by": "Lab2936",
            "worker_or_area": "Saw operator",
            "measured_value": "62",
            "unit": "ug/m3",
            "limit_value": "50",
            "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
            "averaging_period": "8-hour TWA",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/exposure", fields)

    def pk(self, sample_id: str) -> int:
        return int(
            self.sql("SELECT id FROM exposure_samples WHERE sample_id=?", (sample_id,))[
                0
            ][0]
        )

    def test_compare_convert_correct_withdraw_export(self) -> None:
        self.add()
        self.add(
            sample_id="EX-2",
            agent="Noise",
            task_area="Plant yard",
            worker_or_area="Area sample",
            measured_value="88",
            unit="dBA",
            limit_value="90",
            limit_basis="29 CFR 1926.52 Table D-2, entered by manager",
        )
        self.add(sample_id="EX-3", measured_value="50", sampled_date="2027-01-07")
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 3", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("at limit: 1", body)
        self.assertIn("under limit: 1", body)
        self.assertIn("124.00% of limit", body)
        self.assertIn("97.78% of limit", body)
        self.assertIn("100.00% of limit", body)
        self.assertIn("over limit", body)

        # Duplicate identity and invented-nothing refusals.
        for fields, needle in (
            ({"sample_id": "EX-1"}, "already recorded"),
            ({"sample_id": "EX-9", "limit_value": ""}, "limit_value is empty"),
            ({"sample_id": "EX-9", "measured_value": "0"}, "measured_value"),
            ({"sample_id": "EX-9", "measured_value": "-3"}, "measured_value"),
            ({"sample_id": "EX-9", "limit_value": "0"}, "limit_value"),
            ({"sample_id": "EX-9", "limit_basis": ""}, "limit_basis is empty"),
            ({"sample_id": "EX-9", "agent": ""}, "agent is empty"),
        ):
            status, _h, refused = self.c.post(
                "/exposure",
                {
                    "site_id": "1",
                    "agent": "Silica",
                    "task_area": "Bay",
                    "sampled_date": "2027-01-06",
                    "sampled_by": "Lab2936",
                    "worker_or_area": "Operator",
                    "measured_value": "62",
                    "unit": "ug/m3",
                    "limit_value": "50",
                    "limit_basis": "cited standard",
                    "averaging_period": "8-hour TWA",
                    "notes": "",
                    **fields,
                },
            )
            self.assertTrue(status.startswith("400"), (fields, status))
            self.assertIn(needle, refused)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(3,)])

        # Exceedance converts once; under-limit does not convert.
        ex1, ex2, ex3 = self.pk("EX-1"), self.pk("EX-2"), self.pk("EX-3")
        self.post_ok(
            f"/exposure/{ex1}",
            {
                "form": "convert",
                "title": "Wet cutting and ventilation",
                "owner": "Nadia2936",
                "due_date": "2027-01-18",
            },
        )
        self.assertEqual(
            self.sql("SELECT exposure_sample_id FROM actions WHERE title LIKE 'Wet%'"),
            [(ex1,)],
        )
        self.assertEqual(
            self.sql(
                "SELECT action_id IS NOT NULL FROM exposure_samples WHERE id=?",
                (ex1,),
            ),
            [(1,)],
        )
        for pk, needle in ((ex1, "already converted"), (ex2, "not over")):
            status, _h, refused = self.c.post(
                f"/exposure/{pk}",
                {
                    "form": "convert",
                    "title": "Again",
                    "owner": "Nadia2936",
                    "due_date": "2027-01-18",
                },
            )
            self.assertTrue(status.startswith("400"), status)
            self.assertIn(needle, refused)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])

        # Correction with reason moves EX-2 over its limit; old kept.
        self.post_ok(
            f"/exposure/{ex2}",
            {
                "form": "correct",
                "measured_value": "92",
                "limit_value": "90",
                "reason": "Lab reissued result",
                "actor": "Dina2936",
                "event_date": "2027-01-10",
            },
        )
        body = self.get_ok("/exposure")
        self.assertIn("over limit: 2", body)
        self.assertIn("102.22% of limit", body)
        detail = self.get_ok(f"/exposure/{ex2}")
        self.assertIn("88", detail)
        self.assertIn("Lab reissued result", detail)

        # Withdraw leaves the counts; restore brings it back.
        self.post_ok(
            f"/exposure/{ex3}",
            {
                "form": "withdraw",
                "reason": "Pump fault, sample void",
                "actor": "Dina2936",
                "event_date": "2027-01-10",
            },
        )
        self.assertIn("Live samples: 2", self.get_ok("/exposure"))
        self.post_ok(
            f"/exposure/{ex3}",
            {
                "form": "restore",
                "reason": "Pump log recovered",
                "actor": "Dina2936",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live samples: 3", self.get_ok("/exposure"))

        status, _h, text = self.c.request("GET", "/exposure.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 1 + 3)
        self.assertIn("percent_of_limit", rows[0])
        self.assertIn("status", rows[0])
        by_id = {row[0]: row for row in rows[1:]}
        self.assertEqual(by_id["EX-1"][rows[0].index("percent_of_limit")], "124.00")
        self.assertEqual(by_id["EX-1"][rows[0].index("status")], "over limit")
        self.assertEqual(by_id["EX-3"][rows[0].index("status")], "at limit")

    def test_import_bad_then_corrected_then_repeat(self) -> None:
        bad = (
            HEADER + "\n"
            "EX-1;Week Site2936;Silica;Bay;2027-01-06;Lab;Operator;62;ug/m3;50;"
            "29 CFR 1926.1153;8-hour TWA;\n"
            "EX-1;Week Site2936;Silica;Bay;2027-01-06;Lab;Operator;40;ug/m3;;"
            "29 CFR 1926.1153;8-hour TWA;\n"
        ).encode("cp1256")
        status, _h, body = self.c.post(
            "/exposure/import",
            {"encoding": "windows-1256"},
            files={"file": ("lab.csv", bad)},
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("0 imported", body)
        self.assertIn("Line 3", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(0,)])

        good = (
            HEADER + "\n"
            "EX-1;Week Site2936;سيليكا;Bay;2027-01-06;Lab;Operator;62;ug/m3;50;"
            "29 CFR 1926.1153;8-hour TWA;\n"
            "EX-2;Week Site2936;Noise;Yard;2027-01-06;Lab;Area;88;dBA;90;"
            "29 CFR 1926.52;8-hour;\n"
        ).encode("cp1256")
        status, _h, body = self.c.post(
            "/exposure/import",
            {"encoding": "windows-1256"},
            files={"file": ("lab.csv", good)},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2 imported", body)
        self.assertIn("semicolon", body)
        self.assertEqual(
            self.sql("SELECT agent FROM exposure_samples WHERE sample_id='EX-1'"),
            [("سيليكا",)],
        )
        status, _h, body = self.c.post(
            "/exposure/import",
            {"encoding": "windows-1256"},
            files={"file": ("lab.csv", good)},
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("0 imported", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(2,)])


if __name__ == "__main__":
    unittest.main()
