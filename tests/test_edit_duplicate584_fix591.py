"""Editing a case or action into an exact copy of another record is
refused the same way creating that copy is: named, nothing saved,
unless the user confirms it is genuinely separate and writes why.
Editing a record without making it a copy of another stays allowed."""

from tests.test_breaker_fixes import BreakerBase

ZWSP = "\u200b"


class IncidentEditDuplicateTests(BreakerBase):
    def _edit(self, incident_id, **extra):
        fields = {
            "worker_employee_id": "R001",
            "site_id": str(self.riv),
            "incident_date": "2027-01-10",
            "learned_date": "2027-01-10",
            "location": "Slab",
            "description": "alpha591 case",
            "body_part": "arm",
            "object_substance": "tool",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "2",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        fields.update(extra)
        return self.c.post(f"/incidents/{incident_id}/edit", fields)

    def test_edit_into_duplicate_refused_confirm_with_reason(self):
        status, _h, _b = self.injury(description="alpha591 case")
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.injury(description="beta591 case")
        self.assertTrue(status.startswith("303"), status)
        # Editing case 2 onto case 1 (same worker, date, description)
        # must not silently create a second identical recordable case.
        _s, _h, body = self._edit(2)
        self.assertIn("already recorded", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT description FROM incidents ORDER BY id"),
            [("alpha591 case",), ("beta591 case",)],
        )
        # Confirm without a reason is still refused.
        _s, _h, body = self._edit(2, confirm_separate_case="1")
        self.assertIn("reason", body.lower())
        self.assertEqual(
            self.sql("SELECT description FROM incidents WHERE id=2"),
            [("beta591 case",)],
        )
        # Confirmed separate case with a reason: saved, reason audited.
        status, _h, _b = self._edit(
            2,
            confirm_separate_case="1",
            separate_case_reason="Second alpha591, other hand, same day",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT description FROM incidents ORDER BY id"),
            [("alpha591 case",), ("alpha591 case",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE "
                "entity='incident' AND entity_id=2 AND "
                "detail LIKE '%Second alpha591%'"
            ),
            [(1,)],
        )

    def test_edit_across_worker_into_duplicate_refused(self):
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nR002,Second Worker,Hand,"
            "Riverside Tower,2027-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r2.csv", roster.encode())},
        )
        status, _h, _b = self.injury(description="delta591 case")
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.injury(
            worker_employee_id="R002",
            description="gamma591 case",
            incident_date="2027-01-12",
            learned_date="2027-01-12",
        )
        self.assertTrue(status.startswith("303"), status)
        # Moving case 2 to case 1's worker, date and description.
        _s, _h, body = self._edit(2, description="delta591 case")
        self.assertIn("already recorded", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql(
                "SELECT worker_employee_id, incident_date, "
                "description FROM incidents WHERE id=2"
            ),
            [("R002", "2027-01-12", "gamma591 case")],
        )

    def test_edit_without_duplicating_still_allowed(self):
        status, _h, _b = self.injury(description="alpha591 case")
        self.assertTrue(status.startswith("303"), status)
        # Re-saving the same facts is editing itself, not a duplicate.
        status, _h, _b = self._edit(1, location="Deck591")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT location FROM incidents WHERE id=1"), [("Deck591",)]
        )


class ActionEditDuplicateTests(BreakerBase):
    def _action(self, **extra):
        fields = {
            "title": "Guard press591",
            "site_id": str(self.riv),
            "owner": "Omar591",
            "due_date": "2027-08-20",
        }
        fields.update(extra)
        return self.c.post("/actions/new", fields)

    def _edit(self, action_id, **extra):
        fields = {
            "title": "Guard press591",
            "description": "",
            "site_id": str(self.riv),
            "owner": "Omar591",
            "due_date": "2027-08-20",
        }
        fields.update(extra)
        return self.c.post(f"/actions/{action_id}/edit", fields)

    def test_edit_into_duplicate_refused_confirm_with_reason(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self._action(title="Paint rail591")
        self.assertTrue(status.startswith("303"), status)
        # Editing action 2 onto action 1, even respelled, is refused.
        _s, _h, body = self._edit(2, title=f"Guard{ZWSP} press591", owner="omar591")
        self.assertIn("already exists", body)
        self.assertIn("action #1", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT title, owner FROM actions ORDER BY id"),
            [("Guard press591", "Omar591"), ("Paint rail591", "Omar591")],
        )
        # Confirm without a reason is still refused.
        _s, _h, body = self._edit(2, confirm_duplicate_action="1")
        self.assertIn("reason", body.lower())
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=2"), [("Paint rail591",)]
        )
        # Genuinely separate work, confirmed with a reason: saved,
        # stored canonical, reason audited.
        status, _h, _b = self._edit(
            2,
            title=f"Guard{ZWSP} press591",
            confirm_duplicate_action="1",
            duplicate_action_reason="Second press591, same guard",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT title FROM actions ORDER BY id"),
            [("Guard press591",), ("Guard press591",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE "
                "entity='action' AND entity_id=2 AND "
                "detail LIKE '%Second press591%'"
            ),
            [(1,)],
        )

    def test_edit_without_duplicating_still_allowed(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self._edit(1, description="Bay591 detail")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT description FROM actions WHERE id=1"), [("Bay591 detail",)]
        )
        # The edit form itself offers the confirmation and reason.
        _s, _h, body = self.c.request("GET", "/actions/1")
        self.assertIn("confirm_duplicate_action", body)
        self.assertIn("duplicate_action_reason", body)
