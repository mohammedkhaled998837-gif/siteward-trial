"""Owner monthly report fixture, April
2027 — 7,200 hours, H1 J1, TRIR 55.56, DART 27.78; correction
J->I L+4 makes DART 55.56 in version 2, v1 frozen."""

import hashlib
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class OwnerReportTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Owner Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Riverside Tower", opened_date="2027-01-01")
        self.c.post("/sites", fields)
        conn = sqlite3.connect(self.db)
        site = conn.execute("SELECT id FROM sites").fetchone()[0]
        self.site = site
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('',?,'2027-04-01','2027-04-30',"
            "'7200')",
            (site,),
        )
        for num, name, outcome, k, privacy in (
            ("2027-01", "H Worker", "H", 6, 0),
            ("2027-02", "Secret Name", "J", 0, 1),
        ):
            conn.execute(
                "INSERT INTO incidents(case_number,employee_name,site_id,"
                "incident_date,description,case_type,privacy_case,decided,"
                "recordable,outcome,days_away) VALUES(?,?,?,"
                "'2027-04-10','case','injury',?,1,1,?,?)",
                (num, name, site, privacy, outcome, k),
            )
        conn.execute(
            "INSERT INTO actions(title,site_id,owner,due_date,status,"
            "created_date) VALUES('Fix rail',?,'Omar','2027-04-20',"
            "'open','2027-04-05')",
            (site,),
        )
        conn.execute(
            "INSERT INTO inspections(site_id,inspection_date,inspector,"
            "area,status,round_id) VALUES(?,'2027-04-12','Layla',"
            "'Deck','done',1)",
            (site,),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def issue(self, **over):
        fields = {
            "month": "2027-04",
            "site": str(self.site),
            "issuer": "Layla Mansour",
            "cutoff": "2027-05-03",
            "narrative_choice": "text",
            "narrative": "April narrative.",
            "names_choice": "no",
            "reason": "",
        }
        fields.update(over)
        return self.c.post("/reports/owner/issue", fields)

    def test_draft_figures_warnings_and_not_recorded_sections(self):
        _s, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-04&site={self.site}"
        )
        for text in (
            "DRAFT",
            "7200",
            "55.56",
            "27.78",
            "OR-2027-04",
            "not the OSHA 300A",
            "Training",
            "Not recorded",
        ):
            self.assertIn(text, body)
        self.assertNotIn("Secret Name", body)

    def test_issue_unchosen_refused_all_at_once_nothing_saved(self):
        _s, _h, body = self.c.post(
            "/reports/owner/issue", {"month": "2027-04", "site": str(self.site)}
        )
        for text in ("issuer", "cutoff", "narrative", "names"):
            self.assertIn(text, body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='owner'"), [(0,)]
        )

    def test_issue_freeze_double_correction_diff_withdraw(self):
        status, headers, _b = self.issue()
        self.assertTrue(status.startswith("303"), status)
        rid = int(headers["Location"].rsplit("/", 1)[1])
        payload, phash = self.sql(
            "SELECT payload,payload_hash FROM issued_reports WHERE id=?", (rid,)
        )[0]
        self.assertEqual(hashlib.sha256(payload.encode()).hexdigest(), phash)
        _s, _h, body = self.c.request("GET", f"/reports/owner/issued/{rid}")
        self.assertIn("55.56", body)
        self.assertIn("April narrative.", body)
        self.assertNotIn("Secret Name", body)
        # Double issue without reason refused naming version 1.
        _s, _h, body = self.issue()
        self.assertIn("version 1", body)
        # Correct the J case to I with L=4 in the records; v1 frozen.
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE incidents SET outcome='I',"
            "restriction_days=4 WHERE case_number='2027-02'"
        )
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request("GET", f"/reports/owner/issued/{rid}")
        self.assertIn("27.78", body)
        status, headers, _b = self.issue(reason="Case 2027-02 reclassified J to I")
        self.assertTrue(status.startswith("303"), status)
        rid2 = int(headers["Location"].rsplit("/", 1)[1])
        _s, _h, body = self.c.request("GET", f"/reports/owner/issued/{rid2}")
        self.assertIn("supersedes version 1", body)
        self.assertIn("DART", body)
        self.assertIn("55.56", body)
        # v1 payload byte-identical.
        self.assertEqual(
            self.sql("SELECT payload FROM issued_reports WHERE id=?", (rid,)),
            [(payload,)],
        )
        # Withdraw v2, double-withdraw and ghost refused.
        self.c.post(
            f"/reports/owner/issued/{rid2}/withdraw", {"reason": "sent in error"}
        )
        _s, _h, body = self.c.post(
            f"/reports/owner/issued/{rid2}/withdraw", {"reason": "again"}
        )
        self.assertIn("already withdrawn", body)
        status, _h, _b = self.c.post(
            "/reports/owner/issued/99999/withdraw", {"reason": "x"}
        )
        self.assertTrue(status.startswith("404"), status)

    def test_csv_draft_watermark_and_issued_identity(self):
        _s, headers, body = self.c.request(
            "GET", f"/reports/owner.csv?month=2027-04&site={self.site}"
        )
        self.assertIn("DRAFT", str(headers))
        self.assertIn("55.56", body)
        _st, hdrs, _b = self.issue()
        rid = int(hdrs["Location"].rsplit("/", 1)[1])
        _s, headers, body = self.c.request("GET", f"/reports/owner/issued/{rid}.csv")
        self.assertIn("OR-2027-04", body)
        self.assertIn("55.56", body)
        self.assertNotIn("Secret Name", body)


if __name__ == "__main__":
    unittest.main()


class OwnerRecordedSectionsTests(unittest.TestCase):
    setUp = OwnerReportTests.setUp
    tearDown = OwnerReportTests.tearDown
    sql = OwnerReportTests.sql

    def test_training_permits_counts_when_recorded(self):
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO training_records(record_id,worker_id,topic,"
            "standard,training_date,expiry_kind) VALUES('X1','W01',"
            "'Scaffold','1926.454','2027-04-02','trigger')"
        )
        conn.execute(
            "INSERT INTO permits(permit_id,type,site,starts_at,ends_at,"
            "state) VALUES('P1','hot_work','Riverside Tower',"
            "'2027-04-02T08:00','2027-04-02T16:00','closed')"
        )
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-04&site={self.site}"
        )
        self.assertIn("Training records recorded: 1", body)
        self.assertIn("Permits recorded: 1", body)
        self.assertIn("Subcontractor companies", body)


class OwnerInspectionCompletionTests(unittest.TestCase):
    """Task 76 / SW-OWNER-INSP-COMPLETION: completion % with printed
    denominator in draft, CSV and
    issued version. 5 done of 6 planned rounds = 83.33% (5/6)."""

    setUp = OwnerReportTests.setUp
    tearDown = OwnerReportTests.tearDown
    sql = OwnerReportTests.sql
    issue = OwnerReportTests.issue

    def seed_five_of_six(self):
        conn = sqlite3.connect(self.db)
        # setUp already seeded 1 done round; add 4 done + 1 planned.
        for i, status in enumerate(
            ("done", "done", "done", "done", "planned"), start=2
        ):
            conn.execute(
                "INSERT INTO inspections(site_id,inspection_date,"
                "inspector,area,status,round_id) VALUES(?,?,'Layla',"
                "?,?,?)",
                (self.site, f"2027-04-1{i}", f"Area{i}", status, i),
            )
        conn.commit()
        conn.close()

    def test_completion_percent_draft_csv_and_issued(self):
        self.seed_five_of_six()
        _s, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-04&site={self.site}"
        )
        self.assertIn("Inspection completion", body)
        self.assertIn("83.33% (5/6)", body)
        _s, _h, csv = self.c.request(
            "GET", f"/reports/owner.csv?month=2027-04&site={self.site}"
        )
        self.assertIn("Inspection completion", csv)
        self.assertIn("83.33% (5/6)", csv)
        status, headers, _b = self.issue()
        self.assertTrue(status.startswith("303"), status)
        rid = int(headers["Location"].rsplit("/", 1)[1])
        _s, _h, body = self.c.request("GET", f"/reports/owner/issued/{rid}")
        self.assertIn("83.33% (5/6)", body)
        _s, _h, csv = self.c.request("GET", f"/reports/owner/issued/{rid}.csv")
        self.assertIn("83.33% (5/6)", csv)

    def test_completion_not_invented_when_denominator_zero(self):
        conn = sqlite3.connect(self.db)
        conn.execute("DELETE FROM inspections")
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-04&site={self.site}"
        )
        self.assertIn("Inspection completion", body)
        self.assertIn("not computed (denominator 0)", body)
        self.assertNotIn("0.00%", body)

    def test_plan_completion_design_fixture_18_of_19(self):
        # docs 4.2 fixture: planned 20 = 16 on time + 2 late + 1 missed
        # + 0 overdue + 0 not yet due + 1 cancelled-with-reason;
        # completion 18/19 = 94.74%, on time 16/19 = 84.21%
        # (cancelled excluded from the denominator).
        conn = sqlite3.connect(self.db)
        cur = conn.execute(
            "INSERT INTO plan_items(site_id,area,title,item_type,basis,"
            "frequency_kind,calendar,owner,competence_recorded,"
            "active_from,active_to) VALUES(?,'Deck','Weekly deck',"
            "'general','1926.20(b)(2)','weekly','working','Layla',"
            "'yes','2027-04-01','2027-04-30')",
            (self.site,),
        )
        item = cur.lastrowid
        rows = (
            [("completed", 0)] * 16
            + [("completed", 2)] * 2
            + [("missed", 0), ("cancelled", 0)]
        )
        for i, (status, late) in enumerate(rows, start=1):
            due = f"2027-04-{i:02d}"
            done = f"2027-04-{i + late:02d}" if status == "completed" else ""
            conn.execute(
                "INSERT INTO plan_occurrences(item_id,due_date,status,"
                "completed_date,cancel_reason) VALUES(?,?,?,?,?)",
                (
                    item,
                    due,
                    status,
                    done,
                    "area closed" if status == "cancelled" else "",
                ),
            )
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-04&site={self.site}"
        )
        self.assertIn("18/19 = 94.74%", body)
        self.assertIn("16/19 = 84.21%", body)
        _s, _h, csv = self.c.request(
            "GET", f"/reports/owner.csv?month=2027-04&site={self.site}"
        )
        self.assertIn("94.74%", csv)

    def test_old_issued_payload_without_completion_unchanged(self):
        # A version issued before this figure existed must not gain it
        # silently when re-rendered.
        self.seed_five_of_six()
        status, headers, _b = self.issue()
        self.assertTrue(status.startswith("303"), status)
        rid = int(headers["Location"].rsplit("/", 1)[1])
        import json as _json

        payload = _json.loads(
            self.sql("SELECT payload FROM issued_reports WHERE id=?", (rid,))[0][0]
        )
        for key in list(payload):
            if "completion" in key or "plan" in key:
                del payload[key]
        text = _json.dumps(payload)
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE issued_reports SET payload=?,payload_hash=? WHERE id=?",
            (text, hashlib.sha256(text.encode()).hexdigest(), rid),
        )
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request("GET", f"/reports/owner/issued/{rid}")
        self.assertNotIn("83.33% (5/6)", body)
        _s, _h, csv = self.c.request("GET", f"/reports/owner/issued/{rid}.csv")
        self.assertNotIn("83.33% (5/6)", csv)


class OwnerInspectionBreakdownTests(unittest.TestCase):
    """Per-site and per-owner-company breakdown with denominators, plus
    named missed/late/cancelled lists, in draft, CSV and issued.
    Site A (Riverside Tower, Owner Co): 2 completed of 3 planned,
    the missed one named. Site B (North Depot, SteelFix): 1 completed
    + 1 cancelled-with-reason, denominator 1."""

    setUp = OwnerReportTests.setUp
    tearDown = OwnerReportTests.tearDown
    sql = OwnerReportTests.sql
    issue = OwnerReportTests.issue

    def seed_breakdown(self):
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="North Depot", opened_date="2027-01-01")
        )
        conn = sqlite3.connect(self.db)
        site_b = conn.execute(
            "SELECT id FROM sites WHERE name='North Depot'"
        ).fetchone()[0]

        def item(site, area, title, owner):
            return conn.execute(
                "INSERT INTO plan_items(site_id,area,title,item_type,"
                "basis,frequency_kind,calendar,owner,"
                "competence_recorded,active_from,active_to) VALUES"
                "(?,?,?,'general','1926.20(b)(2)','weekly','working',"
                "?,'yes','2027-04-01','2027-04-30')",
                (site, area, title, owner),
            ).lastrowid

        def occ(item_id, due, status, done="", reason=""):
            conn.execute(
                "INSERT INTO plan_occurrences(item_id,due_date,status,"
                "completed_date,cancel_reason) VALUES(?,?,?,?,?)",
                (item_id, due, status, done, reason),
            )

        a = item(self.site, "Deck", "Deck weekly walk", "Owner Co")
        occ(a, "2027-04-06", "completed", "2027-04-06")
        occ(a, "2027-04-07", "completed", "2027-04-09")  # late
        occ(a, "2027-04-08", "missed")
        b = item(site_b, "Scaffold", "Scaffold check", "SteelFix")
        occ(b, "2027-04-06", "completed", "2027-04-06")
        occ(b, "2027-04-13", "cancelled", reason="area closed by client")
        conn.commit()
        conn.close()

    def test_breakdown_and_named_lists_draft_csv_issued(self):
        self.seed_breakdown()
        _s, _h, body = self.c.request("GET", "/reports/owner?month=2027-04&site=all")
        for text in (
            "Inspection breakdown by site",
            "Riverside Tower: completion 2/3 = 66.67%",
            "North Depot: completion 1/1 = 100.00%",
            "Inspection breakdown by owner",
            "Owner Co: completion 2/3 = 66.67%",
            "SteelFix: completion 1/1 = 100.00%",
            "Missed inspections",
            "Deck weekly walk",
            "2027-04-08",
            "Late inspections",
            "2027-04-07",
            "2027-04-09",
            "Cancelled inspections",
            "Scaffold check",
            "area closed by client",
        ):
            self.assertIn(text, body)
        _s, _h, csv = self.c.request("GET", "/reports/owner.csv?month=2027-04&site=all")
        for text in (
            "Riverside Tower",
            "2/3 = 66.67%",
            "North Depot",
            "1/1 = 100.00%",
            "Owner Co",
            "SteelFix",
            "Deck weekly walk",
            "2027-04-08",
            "Scaffold check",
            "area closed by client",
        ):
            self.assertIn(text, csv)
        status, headers, _b = self.issue(site="all")
        self.assertTrue(status.startswith("303"), status)
        rid = int(headers["Location"].rsplit("/", 1)[1])
        _s, _h, body = self.c.request("GET", f"/reports/owner/issued/{rid}")
        self.assertIn("Riverside Tower: completion 2/3 = 66.67%", body)
        self.assertIn("Deck weekly walk", body)
        _s, _h, csv = self.c.request("GET", f"/reports/owner/issued/{rid}.csv")
        self.assertIn("2/3 = 66.67%", csv)
        self.assertIn("Deck weekly walk", csv)

    def test_breakdown_denominator_zero_site_not_invented(self):
        _s, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-04&site={self.site}"
        )
        self.assertIn("Inspection breakdown by site", body)
        self.assertIn("not computed (denominator 0)", body)
        self.assertIn("Missed inspections", body)

    def test_old_issued_payload_without_breakdown_unchanged(self):
        self.seed_breakdown()
        status, headers, _b = self.issue(site="all")
        self.assertTrue(status.startswith("303"), status)
        rid = int(headers["Location"].rsplit("/", 1)[1])
        import json as _json

        payload = _json.loads(
            self.sql("SELECT payload FROM issued_reports WHERE id=?", (rid,))[0][0]
        )
        payload.pop("inspection_breakdown", None)
        text = _json.dumps(payload)
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE issued_reports SET payload=?,payload_hash=? WHERE id=?",
            (text, hashlib.sha256(text.encode()).hexdigest(), rid),
        )
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request("GET", f"/reports/owner/issued/{rid}")
        self.assertNotIn("Inspection breakdown by site", body)
        _s, _h, csv = self.c.request("GET", f"/reports/owner/issued/{rid}.csv")
        self.assertNotIn("Inspection breakdown", csv)
