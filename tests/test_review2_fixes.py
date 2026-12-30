"""Re-review blockers B4/B5 and minors, fixed test-first."""

import ast
import csv
import io
import os
import pathlib
import sqlite3
import tempfile
import unittest

from siteward import forms as formlib
from siteward import ita_templates
from siteward.web import SitewardApp
from tests.test_forms import SITE
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "E001,Omar Hassan,Carpenter,Riverside Tower,2024-01-08,employee\n"
    "E002,Jane Smith,Welder,Riverside Tower,2024-02-01,employee\n"
)
HOURS = (
    "employee_id,site,period_start,period_end,hours_worked\n"
    "E001,Riverside Tower,2026-01-01,2026-01-31,160\n"
    "E002,Riverside Tower,2026-01-01,2026-01-31,160\n"
)


def probe_case(**over):
    case = {
        "id": 1,
        "case_number": "2026-01",
        "job_title": "Carpenter",
        "incident_date": "2026-02-03",
        "location": "Level 3",
        "description": "Sprained ankle",
        "body_part": "wrist",
        "outcome": "H",
        "days_away": 5,
        "restriction_days": 3,
        "case_type": "injury",
        "date_of_birth": "1990-08-23",
        "hire_date": "2024-01-05",
        "sex": "M",
        "treated_in_er": 0,
        "inpatient": 0,
        "time_began_work": "07:00",
        "incident_time": "09:40",
        "nar_before": "Descending a ladder",
        "nar_what_happened": "Slipped on a rung",
        "nar_injury": "Sprained ankle",
        "object_substance": "ladder",
        "date_of_death": "",
        "death": 0,
    }
    case.update(over)
    return case


class ItaDescriptionTests(unittest.TestCase):
    # B4 -----------------------------------------------------------------
    def test_b4_incident_description_carries_all_three(self):
        text = formlib.ita_cases_csv(SITE, 2026, [probe_case()])
        row = next(iter(csv.DictReader(io.StringIO(text))))
        for part in ("Sprained ankle", "wrist", "ladder"):
            self.assertIn(part, row["incident_description"])
        self.assertEqual(row["nar_object_substance"], "ladder")

    def test_b4_missing_body_part_or_object_is_named(self):
        for over, needle in (
            ({"body_part": ""}, "body part"),
            ({"object_substance": ""}, "object"),
        ):
            errors = formlib.validate_cases_for_ita([probe_case(**over)])
            self.assertTrue(any(needle in e for e in errors), (over, errors))

    def test_b4_over_255_refused_not_truncated(self):
        case = probe_case(description="x" * 250)
        errors = formlib.validate_cases_for_ita([case])
        self.assertTrue(any("255" in e for e in errors), errors)

    # B5 -----------------------------------------------------------------
    def test_b5_headers_come_from_official_templates(self):
        self.assertEqual(
            tuple(formlib.ITA_300A_COLUMNS), ita_templates.OFFICIAL_300A_HEADER
        )
        self.assertEqual(
            tuple(formlib.ITA_CASE_COLUMNS), ita_templates.OFFICIAL_300_301_HEADER
        )
        self.assertIs(formlib.ITA_300A_COLUMNS, ita_templates.OFFICIAL_300A_HEADER)
        self.assertIs(formlib.ITA_CASE_COLUMNS, ita_templates.OFFICIAL_300_301_HEADER)

    def test_b5_every_module_reached_from_screen(self):
        pkg = pathlib.Path(__file__).resolve().parent.parent / "siteward"
        modules = {p.stem for p in pkg.glob("*.py")} - {"__init__", "__main__"}
        modules |= {
            f"pages.{p.stem}"
            for p in (pkg / "pages").glob("*.py")
            if p.stem != "__init__"
        }
        seen, stack = set(), ["web"]
        while stack:
            name = stack.pop()
            if name in seen:
                continue
            seen.add(name)
            tree = ast.parse((pkg / (name.replace(".", "/") + ".py")).read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.level >= 1:
                    if node.module:
                        mod = node.module
                        if name.startswith("pages."):
                            mod = mod if mod in modules else f"pages.{mod}"
                        stack.append(mod)
                    else:
                        stack.extend(a.name for a in node.names)
                elif isinstance(node, ast.Import):
                    stack.extend(
                        a.name.split(".")[-1]
                        for a in node.names
                        if a.name.startswith("siteward")
                    )
        self.assertEqual(seen & modules, modules, f"unreached: {modules - seen}")


class Review2WebTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def import_file(self, kind, text):
        return self.c.post(
            f"/import/{kind}",
            {"encoding": "utf-8"},
            files={"file": (f"{kind}.csv", text.encode())},
        )

    def corrections(self):
        return self.c.request("GET", "/corrections")[2]

    def incident_fields(self, **over):
        fields = {
            "worker_employee_id": "E001",
            "site_id": "1",
            "incident_date": "2026-02-03",
            "location": "Level 3",
            "description": "Sprained ankle",
            "body_part": "ankle",
            "object_substance": "ladder",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "5",
            "restricted": "1",
            "restriction_days": "3",
            "physician": "Dr A",
        }
        fields.update(over)
        return fields

    def make_inspection_with_observation(self):
        self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2026-02-01",
                "inspector": "Sara",
                "area": "Slab",
                "status": "planned",
            },
        )
        self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "observed_date": "2026-02-01",
                "observer": "Sara",
                "location": "Grid C4",
                "severity": "high",
                "description": "Guardrail missing",
            },
        )

    # minors: audit detail ------------------------------------------------
    def test_minor_audit_shows_every_changed_field(self):
        self.import_file("roster", ROSTER)
        self.c.post("/incidents/new", self.incident_fields())
        self.c.post(
            "/incidents/1/edit",
            self.incident_fields(
                physician="Dr B", location="Level 9", body_part="wrist"
            ),
        )
        body = self.corrections()
        for needle in (
            "physician Dr A -&gt; Dr B",
            "location Level 3 -&gt; Level 9",
            "body_part ankle -&gt; wrist",
        ):
            self.assertIn(needle, body)

        self.make_inspection_with_observation()
        self.c.post(
            "/observations/1/edit",
            {
                "description": "Guardrail missing",
                "location": "Grid D1",
                "severity": "low",
                "observer": "Omar",
                "observed_date": "2026-02-02",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "North Depot",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.c.post(
            "/inspections/1/edit",
            {
                "site_id": "2",
                "inspection_date": "2026-02-01",
                "inspector": "Sara",
                "area": "Roof",
                "status": "done",
                "notes": "",
            },
        )
        body = self.corrections()
        for needle in (
            "location Grid C4 -&gt; Grid D1",
            "severity high -&gt; low",
            "observer Sara -&gt; Omar",
            "observed_date 2026-02-01 -&gt; 2026-02-02",
            "area Slab -&gt; Roof",
            "status planned -&gt; done",
            "site_id 1 -&gt; 2",
        ):
            self.assertIn(needle, body)

        self.c.post(
            "/actions/new",
            {
                "title": "Fix rail",
                "site_id": "1",
                "owner": "Omar",
                "due_date": "2026-02-10",
            },
        )
        self.c.post(
            "/actions/1/edit",
            {
                "title": "Replace rail",
                "description": "full length",
                "site_id": "2",
                "owner": "Omar",
                "due_date": "2026-02-10",
            },
        )
        self.c.post(
            "/workers/E001",
            {
                "employee_id": "E001",
                "full_name": "Omar Hassan",
                "job_title": "Foreman",
                "site_id": "2",
                "hire_date": "2024-01-08",
                "employment_type": "employee",
            },
        )
        body = self.corrections()
        for needle in (
            "title Fix rail -&gt; Replace rail",
            "site_id 1 -&gt; 2",
            "job_title Carpenter -&gt; Foreman",
        ):
            self.assertIn(needle, body)

    # minors: cleared observation date ------------------------------------
    def test_minor_cleared_observation_date_refused(self):
        self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2026-02-01",
                "inspector": "Sara",
                "area": "Slab",
                "status": "planned",
            },
        )
        _s, _h, body = self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "observed_date": "",
                "observer": "",
                "location": "Grid C4",
                "severity": "high",
                "description": "Guardrail missing",
            },
        )
        self.assertIn("date", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM observations"), [(0,)])
        self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "observed_date": "2026-02-01",
                "observer": "Sara",
                "location": "Grid C4",
                "severity": "high",
                "description": "Guardrail missing",
            },
        )
        _s, _h, body = self.c.post(
            "/observations/1/edit",
            {
                "description": "Guardrail missing",
                "location": "Grid C4",
                "severity": "high",
                "observer": "Sara",
                "observed_date": "",
            },
        )
        self.assertIn("date", body.lower())
        self.assertEqual(
            self.sql("SELECT observed_date FROM observations"), [("2026-02-01",)]
        )

    # minors: unknown-column valid-only wording ---------------------------
    def test_minor_unknown_column_wording_names_column(self):
        text = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type,favorite_color\n"
            "E001,Omar Hassan,Carpenter,Riverside Tower,"
            "2024-01-08,employee,blue\n"
        )
        _s, _h, body = self.import_file("roster", text)
        self.assertIn("favorite_color", body)
        self.assertNotIn("lines 1 will be skipped", body)
        self.assertIn("column", body.lower())
        self.assertIn("discard", body.lower())

    # minors: special-criterion type override announced -------------------
    def test_minor_special_criterion_override_announced(self):
        self.import_file("roster", ROSTER)
        _s, headers, _b = self.c.post(
            "/incidents/new",
            self.incident_fields(
                case_type="skin",
                special_criterion="needlestick",
                medical_beyond_first_aid="1",
            ),
        )
        location = dict(headers).get("Location", "/incidents/1")
        _s, _h, body = self.c.request("GET", location)
        self.assertIn("needlestick", body.lower())
        self.assertIn("set by", body.lower())
        self.assertIn("privacy", body.lower())

    # minors: reversing a roster batch must not orphan hours -------------
    def test_minor_roster_reverse_refused_while_hours_depend(self):
        self.import_file("roster", ROSTER)
        self.import_file("hours", HOURS)
        _s, _h, body = self.c.post("/import/batch/1/reverse", {})
        # The refusal names every dependent and changes nothing, so
        # no hours row is left naming a worker who vanished.
        for employee_id in ("E001", "E002"):
            self.assertIn(employee_id, body)
        self.assertIn("1 hours row(s)", body)
        self.assertIn("would orphan them", body)
        self.assertIn("Nothing was reversed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(2,)])
        self.assertEqual(
            self.sql("SELECT reversed_date FROM applied_files WHERE id=1"),
            [("",)],
        )
        _s, _h, body = self.c.request("GET", "/hours")
        self.assertNotIn("no worker", body.lower())
        self.assertIn("E001", body)
        _s, _h, body = self.c.request(
            "GET", "/reports?site=all&start=2026-01-01&end=2026-01-31"
        )
        self.assertNotIn("no worker", body.lower())
        # The way back the refusal names: reverse the later hours
        # batch first, then the roster batch reverses cleanly.
        self.c.post("/import/batch/2/reverse", {})
        _s, _h, body = self.c.post("/import/batch/1/reverse", {})
        self.assertIn("Batch #1 reversed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(0,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(0,)])


if __name__ == "__main__":
    unittest.main()
