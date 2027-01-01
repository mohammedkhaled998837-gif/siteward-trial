"""Mistyped inspection result/notes corrected on its screen.

Hand calculation first (today 2027-01-11): grinder interval 30
days, inspected 2027-01-10 typed pass, notes "guard ok" ->
cleared 1, failed 0, next due 2027-02-09. Correcting the result
to fail and notes to "guard cracked" (inspector and date
unchanged) -> cleared 0, failed 1, out of service, old -> new
named for both. Blank result and an identical correction are
refused and change nothing. Ladder, same dates: correcting pass
to fail with no defect notes is refused (ladder recording rule);
with notes "rung cracked" it stands do-not-use.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionResultCorrectionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, body = self.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def test_equipment_result_corrected_pass_to_fail(self) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": "GR-2310S4",
                "kind": "grinder",
                "description": "Angle grinder 2310S4",
                "site": "Alpha2310S4",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.post_ok(
            "/equipment/1/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Nadia2310S4",
                "result": "pass",
                "notes": "guard ok",
            },
        )
        body = self.get("/equipment")
        self.assertIn("cleared: 1", body)
        self.assertIn("failed: 0", body)
        self.assertIn("next due: 2027-02-09", body)

        for fields, needle in (
            (
                {
                    "inspector": "Nadia2310S4",
                    "inspection_date": "2027-01-10",
                    "result": "",
                    "notes": "guard cracked",
                    "reason": "result misread",
                },
                "result",
            ),
            (
                {
                    "inspector": "Nadia2310S4",
                    "inspection_date": "2027-01-10",
                    "result": "pass",
                    "notes": "guard ok",
                    "reason": "result misread",
                },
                "already",
            ),
        ):
            _status, refused = self.post(
                "/equipment/inspection/1/correct-inspector", fields
            )
            self.assertIn(needle, refused)
            self.assertIn("cleared: 1", self.get("/equipment"))

        self.post_ok(
            "/equipment/inspection/1/correct-inspector",
            {
                "inspector": "Nadia2310S4",
                "inspection_date": "2027-01-10",
                "result": "fail",
                "notes": "guard cracked",
                "reason": "result misread from sheet",
            },
        )
        body = self.get("/equipment")
        self.assertIn("cleared: 0", body)
        self.assertIn("failed: 1", body)
        self.assertIn("out of service (failed inspection)", body)
        self.assertIn("result pass -&gt; fail", body)
        self.assertIn("notes guard ok -&gt; guard cracked", body)
        self.assertIn("result misread from sheet", body)

    def test_ladder_result_corrected_needs_defect_notes(self) -> None:
        self.post_ok(
            "/ladders",
            {
                "item_id": "LAD-2310S4",
                "description": "Extension ladder 2310S4",
                "site": "Alpha2310S4",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.post_ok(
            "/ladders/1/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Nadia2310S4",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertIn("cleared: 1", self.get("/ladders"))
        _status, refused = self.post(
            "/ladders/inspection/1/correct-inspector",
            {
                "inspector": "Nadia2310S4",
                "inspection_date": "2027-01-10",
                "result": "fail",
                "notes": "",
                "reason": "result misread",
            },
        )
        self.assertIn("notes", refused)
        self.assertIn("cleared: 1", self.get("/ladders"))
        self.post_ok(
            "/ladders/inspection/1/correct-inspector",
            {
                "inspector": "Nadia2310S4",
                "inspection_date": "2027-01-10",
                "result": "fail",
                "notes": "rung cracked",
                "reason": "result misread from sheet",
            },
        )
        body = self.get("/ladders")
        self.assertIn("do not use: 1", body)
        self.assertIn("result pass -&gt; fail", body)
        self.assertIn("rung cracked", body)
