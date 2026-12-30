"""Control characters in case/training withdraw reasons refused.

Hand calc: the length caps guard size, but a pasted binary column
shift froze NUL/escape bytes into the withdraw reason printed on
the case page and the training history. Create 1 case: withdraw
reason with NUL, then with a trailing VT, must be refused naming
the field and the code, case unwithdrawn, reason empty, audit
unchanged; a clean Arabic two-line reason with a tab withdraws
whole. Import 1 training record: BEL, then trailing FF, refused
the same way; clean two-line Arabic withdraws whole.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS
from tests.test_training_permits import TrainingPermitsBase


class CaseWithdrawReasonControlCharTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2329",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr2329",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site2329"))
        s, _h, b = self.c.post(
            "/incidents/new",
            {
                "employee_name": "Worker2329",
                "site_id": "1",
                "incident_date": "2027-03-10",
                "learned_date": "2027-03-11",
                "description": "fall2329",
                "new_case": "1",
                "work_related": "1",
                "days_away": "3",
                "restriction_days": "0",
                "case_type": "injury",
                "medical_beyond_first_aid": "1",
            },
        )
        assert str(s).startswith("303"), (s, b)

    def tearDown(self):
        self.tmp.cleanup()

    def state(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT withdrawn, withdraw_reason FROM incidents"
        ).fetchone()
        audits = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        conn.close()
        return row, audits

    def test_control_chars_refused_named_nothing_saved(self):
        _row, audits = self.state()
        for reason, code in (("dupe\x00entry", "U+0000"), ("dupe entry\x0b", "U+000B")):
            with self.subTest(code=code):
                s, _h, b = self.c.post("/incidents/1/withdraw", {"reason": reason})
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn("Withdraw reason", b)
                self.assertIn(code, b)
                row, after = self.state()
                self.assertEqual(row, (0, ""))
                self.assertEqual(after, audits)

    def test_clean_arabic_tab_newline_withdraws_whole(self):
        reason = "إدخال مكرر\tاتأكد\nالسطر التاني"
        s, _h, b = self.c.post("/incidents/1/withdraw", {"reason": reason})
        self.assertTrue(str(s).startswith("303"), (s, b))
        row, _audits = self.state()
        self.assertEqual(row, (1, reason))


class TrainingWithdrawReasonControlCharTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        _s, _h, body = self.upload_training(
            "CC-1,W01,Crane,1926.1427,2026-01-10,Trainer,"
            "osha_calendar,2031-01-10,,,cert1\n",
        )
        assert "1 imported" in body, body
        self.pk = self.sql("SELECT id FROM training_records WHERE record_id='CC-1'")[0][
            0
        ]

    def state(self):
        row = self.sql(
            "SELECT withdrawn, withdraw_reason FROM training_records "
            f"WHERE id={self.pk}"
        )[0]
        audits = self.sql("SELECT COUNT(*) FROM audit_log")[0][0]
        return row, audits

    def test_control_chars_refused_named_nothing_saved(self):
        _row, audits = self.state()
        for reason, code in (("wrong\x07cert", "U+0007"), ("wrong cert\x0c", "U+000C")):
            with self.subTest(code=code):
                s, _h, b = self.c.post(
                    f"/training/{self.pk}/withdraw", {"reason": reason}
                )
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn("Withdraw reason", b)
                self.assertIn(code, b)
                row, after = self.state()
                self.assertEqual(row, (0, ""))
                self.assertEqual(after, audits)

    def test_clean_arabic_tab_newline_withdraws_whole(self):
        reason = "شهادة غلط\tاتأكدت\nالسطر التاني"
        s, _h, b = self.c.post(f"/training/{self.pk}/withdraw", {"reason": reason})
        self.assertTrue(str(s).startswith("303"), (s, b))
        row, _audits = self.state()
        self.assertEqual(row, (1, reason))
