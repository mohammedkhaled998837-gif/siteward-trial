"""A full quarter — sites open/close, manager
handover, round returned/reworked, issued monthlies, quarter
reconciliation."""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROOT = Path(__file__).resolve().parent.parent
QUARTER = ROOT / "fixtures" / "quarter"
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"

SITE_ANSWERS = {
    "is_establishment": "1",
    "opened_date": "2027-01-01",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "shared_log_with": "",
    "street_address": "1 Yard Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "industry_description": "Construction",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
}


def without_tokens(body: str) -> str:
    # Each fetch embeds fresh CSRF/submit tokens; the issued
    # page is frozen in every other byte, so normalize only those.
    return re.sub(
        r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+(")', r"\g<1>TOKEN\g<2>", body
    )


class QuarterBase(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Quarter Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def make_site(self, name, **overrides):
        fields = dict(SITE_ANSWERS, name=name)
        fields.update(overrides)
        return self.c.post("/sites", fields)

    def site_id(self, name):
        return self.sql("SELECT id FROM sites WHERE name=?", (name,))[0][0]

    def import_fixture(self, kind, filename):
        data = (QUARTER / filename).read_bytes()
        return self.c.post(
            f"/import/{kind}", {"encoding": "utf-8"}, files={"file": (filename, data)}
        )

    def case(
        self, site, employee, date, description, case_type="injury", learned="", **kw
    ):
        fields = {
            "worker_employee_id": employee,
            "site_id": str(self.site_id(site)),
            "incident_date": date,
            "learned_date": learned or date,
            "location": "Work area",
            "description": description,
            "body_part": kw.pop("body_part", "arm"),
            "object_substance": kw.pop("object_substance", "tool"),
            "case_type": case_type,
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
        }
        fields.update(kw)
        status, headers, body = self.c.post("/incidents/new", fields)
        self.assertTrue(status.startswith("303"), (status, body))
        return int(headers["Location"].rsplit("/", 1)[1])

    def january(self):
        for name in ("Riverside Tower", "North Depot", "Quarry Ridge"):
            self.make_site(name)
        self.import_fixture("roster", "roster-january.csv")
        self.import_fixture("hours", "hours-january.csv")
        self.ids = {}
        self.ids["R1"] = self.case(
            "Riverside Tower",
            "R002",
            "2027-01-08",
            "Sprained right ankle",
            days_away="6",
            restricted="1",
            restriction_days="2",
            medical_beyond_first_aid="1",
        )
        self.ids["R0"] = self.case(
            "Riverside Tower",
            "R005",
            "2027-01-12",
            "Laceration requiring sutures",
            medical_beyond_first_aid="1",
        )
        self.ids["N1"] = self.case(
            "North Depot",
            "N003",
            "2027-01-19",
            "Back strain",
            restricted="1",
            restriction_days="5",
            medical_beyond_first_aid="1",
        )
        self.ids["Q1"] = self.case(
            "Quarry Ridge",
            "Q002",
            "2027-01-25",
            "Contact dermatitis",
            case_type="skin",
            privacy_case="1",
            medical_beyond_first_aid="1",
        )

    def issue_month(self, start, end):
        return self.c.post("/reports/issue", {"start": start, "end": end, "reason": ""})


class SiteLifecycleTests(QuarterBase):
    def test_opening_questions_unchosen_refused_nothing_saved(self):
        _s, _h, body = self.c.post(
            "/sites", {"name": "Harbor Yard", "is_establishment": "1"}
        )
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])

    def test_year_or_longer_shared_log_refused_with_rule(self):
        _s, _h, body = self.make_site(
            "Harbor Yard",
            opened_date="2027-02-16",
            log_arrangement="shared_log",
            shared_log_with="Riverside Tower",
        )
        self.assertIn("1904.30", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])

    def test_short_term_shared_log_needs_named_log(self):
        _s, _h, body = self.make_site(
            "Short Yard",
            expected_duration="short_term",
            log_arrangement="shared_log",
            shared_log_with="",
        )
        self.assertIn("Nothing was saved", body)
        self.make_site("Riverside Tower")
        self.make_site(
            "Short Yard",
            expected_duration="short_term",
            log_arrangement="shared_log",
            shared_log_with="Riverside Tower",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(2,)])


class RoundReturnTests(QuarterBase):
    def test_return_rework_v2_beside_v1_action_not_duplicated(self):
        self.january()
        riv = self.site_id("Riverside Tower")
        _s, headers, _b = self.c.post(
            "/inspections",
            {
                "site_id": str(riv),
                "inspection_date": "2027-02-05",
                "inspector": "Sara Supervisor",
                "area": "Slab edge",
                "status": "done",
            },
        )
        insp = int(headers["Location"].rsplit("/", 1)[1])
        self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2027-02-05",
                "observer": "Sara Supervisor",
                "location": "Grid C4",
                "description": "Guardrail section missing",
            },
            files={"photo": ("edge.jpg", JPEG)},
        )
        self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2027-02-05",
                "observer": "Sara Supervisor",
                "location": "Grid D1",
                "description": "Housekeeping poor",
            },
        )
        self.c.post(
            "/actions/new?observation_id=1",
            {
                "title": "Replace guardrail",
                "site_id": str(riv),
                "owner": "Omar Haddad",
                "due_date": "2027-02-12",
                "observation_id": "1",
            },
        )
        self.c.post(f"/inspections/{insp}/submit", {"submitted_by": "Sara Supervisor"})
        _s, _h, body = self.c.post(
            f"/inspections/{insp}/return", {"reason": "", "returned_by": "Layla"}
        )
        self.assertIn("Nothing was saved", body)
        self.c.post(
            f"/inspections/{insp}/return",
            {
                "reason": "Guardrail photo missing; housekeeping too vague",
                "returned_by": "Layla Mansour",
            },
        )
        # Recall before rework, then return again.
        self.c.post(
            f"/inspections/{insp}/recall-return", {"reason": "Sent to wrong round"}
        )
        self.c.post(
            f"/inspections/{insp}/return",
            {
                "reason": "Guardrail photo missing; housekeeping too vague",
                "returned_by": "Layla Mansour",
            },
        )
        # Rework: amend obs 1, withdraw obs 2, add obs 3.
        self.c.post(
            "/observations/1/edit",
            {
                "description": "Guardrail section missing at slab edge, "
                "grid C4, photo attached",
                "location": "Grid C4",
                "severity": "high",
                "observer": "Sara Supervisor",
                "observed_date": "2027-02-06",
            },
        )
        self.c.post(
            "/observations/2/withdraw", {"reason": "Duplicate of grid C4 finding"}
        )
        self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2027-02-06",
                "observer": "Sara Supervisor",
                "location": "Grid E2",
                "description": "Edge protection net torn",
            },
        )
        _s, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara Supervisor"}
        )
        v2 = int(headers["Location"].rsplit("/", 1)[1])
        self.assertNotEqual(v2, insp)
        _s, _h, body = self.c.request("GET", f"/inspections/{v2}")
        self.assertIn("version 2", body.lower())
        self.assertIn("Guardrail section missing at slab edge", body)
        self.assertIn("Edge protection net torn", body)
        _s, _h, v1 = self.c.request("GET", f"/inspections/{insp}")
        self.assertIn("Guardrail section missing", v1)
        self.assertIn("Housekeeping poor", v1)
        # Spawned action kept by choice, never duplicated.
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.c.post(f"/inspections/{v2}/spawned-actions", {"action_choice_1": "keep"})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.assertEqual(self.sql("SELECT status FROM actions WHERE id=1"), [("open",)])
        # Withdraw rework back to v1 with a reason.
        self.c.post(
            f"/inspections/{v2}/withdraw-rework", {"reason": "Wrong round reworked"}
        )
        _s, _h, body = self.c.request("GET", "/inspections")
        self.assertIn("version 1", body.lower())


class HandoverTests(QuarterBase):
    def test_handover_blank_fields_refused_and_history_visible(self):
        self.january()
        _s, _h, body = self.c.post(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": "",
                "effective_date": "",
                "reason": "",
                "reassign_open_actions": "",
            },
        )
        self.assertIn("Nothing was saved", body)
        self.c.post(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": "Omar Haddad",
                "effective_date": "2027-03-01",
                "reason": "Rotation",
                "reassign_open_actions": "no",
            },
        )
        _s, _h, body = self.c.request("GET", "/settings")
        self.assertIn("Omar Haddad", body)
        self.assertIn("Layla Mansour", body)
        _s, _h, body = self.c.request("GET", "/corrections")
        self.assertIn("Layla Mansour -&gt; Omar Haddad", body)


if __name__ == "__main__":
    unittest.main()
