"""Quarter review B1-B5 + minors: each test fails before its fix."""

from tests.test_quarter_month import QuarterBase


class ClosureFormTests(QuarterBase):
    def test_b1_entry_owner_rendered_and_refusal_has_form(self):
        self.make_site("North Depot")
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nN001,North Worker,Hand,North Depot,"
            "2027-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
        )
        case_id = self.case(
            "North Depot",
            "N001",
            "2027-03-13",
            "Cut requiring sutures",
            medical_beyond_first_aid="1",
        )
        north = self.site_id("North Depot")
        _s, _h, body = self.c.request("GET", f"/sites/{north}")
        self.assertIn(f"name='entry_owner_{case_id}'", body)
        _s, _h, body = self.c.post(
            f"/sites/{north}/close",
            {"closed_date": "2027-03-16", "closure_reason": "Done"},
        )
        self.assertIn("Nothing was saved", body)
        self.assertIn(f"action='/sites/{north}/close'", body)
        self.assertIn(f"name='entry_owner_{case_id}'", body)
        self.assertIn("name='closed_date'", body)
        self.assertIn("value='2027-03-16'", body)
        _s, _headers, _b = self.c.post(
            f"/sites/{north}/close",
            {
                "closed_date": "2027-03-16",
                "closure_reason": "Done",
                f"entry_owner_{case_id}": "Omar Haddad",
            },
        )
        self.assertTrue(_s.startswith("303"), _s)
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=?", (north,)),
            [("2027-03-16",)],
        )
        _s, _h, body = self.c.request("GET", "/corrections")
        self.assertIn("Omar Haddad", body)


class HandoverTests2(QuarterBase):
    def test_b4_settings_rename_bypass_closed_and_date_order(self):
        self.january()
        self.issue_month("2027-01-01", "2027-01-31")
        _s, _h, body = self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Quarter Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Omar Haddad",
                "safety_manager_since": "2027-03-01",
            },
        )
        self.assertIn("handover", body.lower())
        self.assertEqual(
            self.sql("SELECT name FROM manager_tenure WHERE effective_to=''"),
            [("Layla Mansour",)],
        )
        _s, _h, body = self.c.post(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": "Omar Haddad",
                "effective_date": "2026-12-01",
                "reason": "Rotation",
                "reassign_open_actions": "no",
            },
        )
        self.assertIn("2027-01-01", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(1,)])
        _s, _h, body = self.c.post(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": "Omar Haddad",
                "effective_date": "not-a-date",
                "reason": "Rotation",
                "reassign_open_actions": "no",
            },
        )
        self.assertIn("Nothing was saved", body)


class LifecycleTests(QuarterBase):
    def test_b5_pre_opening_records_refused(self):
        self.make_site("Harbor Yard", opened_date="2027-02-16")
        harbor = self.site_id("Harbor Yard")
        _s, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": str(harbor),
                "inspection_date": "2027-01-10",
                "inspector": "Sara",
                "status": "done",
            },
        )
        self.assertIn("2027-02-16", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM inspections"), [(0,)])
        _s, _h, body = self.c.post(
            "/incidents/new",
            {
                "employee_name": "A Worker",
                "site_id": str(harbor),
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "description": "Cut",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )
        self.assertIn("2027-02-16", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(0,)])
        hours = (
            "employee_id,site,period_start,period_end,hours_worked\n"
            "H001,Harbor Yard,2027-01-01,2027-01-31,100\n"
        )
        # Roster first (worker must exist), dated after opening hire.
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nH001,Harbor Worker,Hand,Harbor Yard,"
            "2027-02-16,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
        )
        _s, _h, body = self.c.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("h.csv", hours.encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("2027-02-16", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(0,)])

    def test_b5_shared_log_validated_and_honoured(self):
        self.make_site("Main Yard")
        _s, _h, body = self.make_site(
            "Short Yard",
            expected_duration="short_term",
            log_arrangement="shared_log",
            shared_log_with="Nowhere Yard",
        )
        self.assertIn("Nowhere Yard", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(1,)])
        self.make_site(
            "Short Yard",
            expected_duration="short_term",
            log_arrangement="shared_log",
            shared_log_with="Main Yard",
        )
        short = self.site_id("Short Yard")
        main = self.site_id("Main Yard")
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nS001,Short Worker,Hand,Short Yard,"
            "2027-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
        )
        self.case(
            "Short Yard",
            "S001",
            "2027-01-10",
            "Cut at short yard",
            medical_beyond_first_aid="1",
        )
        _s, _h, body = self.c.request("GET", f"/forms/300?site={short}&year=2027")
        self.assertIn("Main Yard", body)
        self.assertIn("shared", body.lower())
        self.assertNotIn("Totals", body)
        _s, _h, body = self.c.request("GET", f"/forms/300?site={main}&year=2027")
        self.assertIn("Cut at short yard", body)
        _s, _h, body = self.c.request("GET", "/ita/300a-all.csv?year=2027")
        self.assertNotIn("Short Yard", body)

    def test_b5_invalid_dates_and_closed_site_action(self):
        _s, _h, body = self.make_site("Bad Date Yard", opened_date="not-a-date")
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])
        self.make_site("North Depot", opened_date="2027-02-01")
        north = self.site_id("North Depot")
        _s, _h, body = self.c.post(
            f"/sites/{north}/close",
            {"closed_date": "2027-01-01", "closure_reason": "Done"},
        )
        self.assertIn("2027-02-01", body)
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=?", (north,)), [("",)]
        )
        self.c.post(
            f"/sites/{north}/close",
            {"closed_date": "2027-03-16", "closure_reason": "Done"},
        )
        _s, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "New work",
                "site_id": str(north),
                "owner": "Omar",
                "due_date": "2027-03-20",
            },
        )
        self.assertIn("closed", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])


class SummaryCountTests(QuarterBase):
    def test_minor_summary_counts_current_versions_only(self):
        self.make_site("Riverside Tower")
        riv = self.site_id("Riverside Tower")
        _s, headers, _b = self.c.post(
            "/inspections",
            {
                "site_id": str(riv),
                "inspection_date": "2027-02-05",
                "inspector": "Sara",
                "area": "Formwork",
                "status": "done",
            },
        )
        insp = int(headers["Location"].rsplit("/", 1)[1])
        for desc in ("One", "Two"):
            self.c.post(
                f"/inspections/{insp}",
                {
                    "form": "observation",
                    "observed_date": "2027-02-05",
                    "observer": "Sara",
                    "description": desc,
                },
            )
        self.c.post(f"/inspections/{insp}/submit", {"submitted_by": "Sara"})
        self.c.post(
            f"/inspections/{insp}/return", {"reason": "Vague", "returned_by": "Layla"}
        )
        self.c.post("/observations/2/withdraw", {"reason": "Duplicate"})
        self.c.post(f"/inspections/{insp}/resubmit", {"submitted_by": "Sara"})
        _s, _h, body = self.c.request(
            "GET", "/reports?site=all&start=2027-02-01&end=2027-02-28"
        )
        self.assertIn("Inspections in period (all sites): 1", body)
        self.assertIn("Formwork: 1", body)
