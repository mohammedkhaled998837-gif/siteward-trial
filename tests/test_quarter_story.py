"""Quarter story tests, split from test_quarter_month (move-only)."""

import unittest

from tests.test_quarter_month import QuarterBase, without_tokens


class QuarterStoryTests(QuarterBase):
    def test_full_quarter_reconciles_to_issued_monthlies(self):
        self.january()
        # January action closed with evidence, verified by Layla.
        self.c.post(
            "/actions/new",
            {
                "title": "Fix guardrail",
                "site_id": str(self.site_id("Riverside Tower")),
                "owner": "Layla Mansour",
                "due_date": "2027-01-20",
            },
        )
        self.c.post(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Photo of new rail",
                "verified_by": "Layla Mansour",
            },
        )
        _s, _h, body = self.c.request(
            "GET", "/reports?site=all&start=2027-01-01&end=2027-01-31"
        )
        for text in ("3844", "208.12", "104.06"):
            self.assertIn(text, body)
        self.assertNotIn("Harbor Yard", body)
        self.issue_month("2027-01-01", "2027-01-31")
        _s, _h, jan_issued = self.c.request("GET", "/reports/issued/1")
        self.assertIn("Layla Mansour", jan_issued)
        self.assertIn("208.12", jan_issued)

        # February: Harbor Yard opens mid-month.
        self.make_site("Harbor Yard", opened_date="2027-02-16")
        self.import_fixture("roster", "roster-harbor-yard.csv")
        self.import_fixture("hours", "hours-february.csv")
        self.case(
            "Riverside Tower",
            "R007",
            "2027-02-11",
            "Occupational hearing loss",
            case_type="hearing_loss",
            special_criterion="hearing_loss",
        )
        self.case(
            "Harbor Yard",
            "H002",
            "2027-02-20",
            "Fractured wrist",
            days_away="3",
            medical_beyond_first_aid="1",
        )
        self.case("North Depot", "N004", "2027-02-24", "Cut cleaned and bandaged")
        _s, _h, body = self.c.request(
            "GET", "/reports?site=all&start=2027-02-01&end=2027-02-28"
        )
        for text in ("4237", "421", "94.41", "47.20"):
            self.assertIn(text, body)
        self.issue_month("2027-02-01", "2027-02-28")

        # March: handover, hours, cases, reclassification.
        self.c.post(
            "/actions/new",
            {
                "title": "North Depot lighting",
                "site_id": str(self.site_id("North Depot")),
                "owner": "Layla Mansour",
                "due_date": "2027-03-10",
            },
        )
        north_action = self.sql("SELECT MAX(id) FROM actions")[0][0]
        _s, _h, body = self.c.post(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": "Omar Haddad",
                "effective_date": "2027-03-01",
                "reason": "Rotation",
                "reassign_open_actions": "yes",
            },
        )
        self.assertEqual(
            self.sql("SELECT owner FROM actions WHERE id=?", (north_action,)),
            [("Omar Haddad",)],
        )
        self.assertEqual(
            self.sql("SELECT verified_by FROM actions WHERE id=1"), [("Layla Mansour",)]
        )
        self.import_fixture("hours", "hours-march.csv")
        self.case(
            "Quarry Ridge",
            "Q004",
            "2027-03-06",
            "Work-aggravated asthma",
            case_type="respiratory",
            restricted="1",
            restriction_days="7",
            medical_beyond_first_aid="1",
        )
        undecided = self.case(
            "North Depot",
            "N006",
            "2027-03-10",
            "Forearm cut under review",
            undecided="1",
        )
        n2 = self.case(
            "North Depot",
            "N005",
            "2027-03-12",
            "Laceration requiring sutures",
            learned="2027-03-13",
            medical_beyond_first_aid="1",
        )
        self.case(
            "Harbor Yard",
            "H004",
            "2027-03-18",
            "Carbon monoxide poisoning",
            case_type="poisoning",
            medical_beyond_first_aid="1",
        )
        self.case(
            "Riverside Tower",
            "R009",
            "2027-03-22",
            "Fatal fall from leading edge",
            death="1",
            date_of_death="2027-03-22",
            medical_beyond_first_aid="1",
        )
        # Reclassify the January sutures case J -> H.
        self.c.post(
            f"/incidents/{self.ids['R0']}/edit",
            {
                "worker_employee_id": "R005",
                "site_id": str(self.site_id("Riverside Tower")),
                "incident_date": "2027-01-12",
                "learned_date": "2027-01-12",
                "location": "Work area",
                "description": "Laceration requiring sutures",
                "body_part": "left hand",
                "object_substance": "cutting disc",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "4",
                "restricted": "1",
                "restriction_days": "1",
                "medical_beyond_first_aid": "1",
            },
        )
        # Issued January is frozen: still Layla, still J-era figures.
        _s, _h, jan_after = self.c.request("GET", "/reports/issued/1")
        self.assertEqual(without_tokens(jan_issued), without_tokens(jan_after))

        # Closure refused naming every blocker.
        north = self.site_id("North Depot")
        _s, _h, body = self.c.post(
            f"/sites/{north}/close",
            {"closed_date": "2027-03-16", "closure_reason": "Project done"},
        )
        self.assertIn("North Depot lighting", body)
        self.assertIn("undecided", body.lower())
        self.assertIn("7", body)
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=?", (north,)), [("",)]
        )
        # Decide the undecided case (first aid only), then close with
        # the action transferred and the 7-day entry owner named.
        self.c.post(
            f"/incidents/{undecided}/edit",
            {
                "worker_employee_id": "N006",
                "site_id": str(north),
                "incident_date": "2027-03-10",
                "learned_date": "2027-03-10",
                "location": "Work area",
                "description": "Forearm cut under review",
                "body_part": "forearm",
                "object_substance": "sheet edge",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
            },
        )
        _s, _h, body = self.c.post(
            f"/sites/{north}/close",
            {
                "closed_date": "2027-03-16",
                "closure_reason": "Project done",
                f"action_owner_{north_action}": "Omar Haddad",
                f"entry_owner_{n2}": "Omar Haddad",
            },
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=?", (north,)),
            [("2027-03-16",)],
        )
        # Closed site refuses new entries after closure; log printable.
        _s, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": str(north),
                "inspection_date": "2027-03-20",
                "inspector": "Omar Haddad",
                "status": "planned",
            },
        )
        self.assertIn("closed", body.lower())
        _s, _h, body = self.c.request("GET", f"/forms/300?site={north}&year=2027")
        self.assertIn("North Depot", body)
        late_hours = (
            "employee_id,site,period_start,period_end,"
            "hours_worked\n"
            "N001,North Depot,2027-03-17,2027-03-31,80\n"
        )
        _s, _h, body = self.c.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("late.csv", late_hours.encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("closed", body.lower())

        self.issue_month("2027-03-01", "2027-03-31")
        _s, _h, mar_issued = self.c.request("GET", "/reports/issued/3")
        self.assertIn("Omar Haddad", mar_issued)
        self.assertIn("148.18", mar_issued)

        _s, _h, body = self.c.request("GET", "/reports/quarter?year=2027&quarter=1")
        for text in (
            "12130",
            "148.39",
            "82.44",
            "4842",
            "3153",
            "2911",
            "1224",
            "123.92",
            "326.80",
        ):
            self.assertIn(text, body)
        self.assertNotIn("150.24", body)
        # Reconciliation: exactly the caused Q1-R0 difference.
        self.assertIn("reclassified", body.lower())
        for text in ("+1", "-1", "+4"):
            self.assertIn(text, body)

    def test_reopen_closed_site_with_reason(self):
        self.january()
        north = self.site_id("North Depot")
        self.c.post(
            f"/sites/{north}/close",
            {"closed_date": "2027-03-16", "closure_reason": "Project done"},
        )
        _s, _h, body = self.c.post(f"/sites/{north}/reopen", {"reason": ""})
        self.assertIn("Nothing was saved", body)
        self.c.post(f"/sites/{north}/reopen", {"reason": "Snagging crew returned"})
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=?", (north,)), [("",)]
        )
        _s, _h, body = self.c.request("GET", "/corrections")
        self.assertIn("Snagging crew returned", body)


if __name__ == "__main__":
    unittest.main()
