"""A case typed by name only is the same worker as the roster-linked
case of that name: recording (or editing into) a copy with the same
date and description is refused named, nothing saved, unless the
user confirms it is genuinely separate and writes why. Two roster
workers who share a name but carry different employee IDs are
different people, so their matching cases are not blocked."""

from tests.test_breaker_fixes import BreakerBase

ZWSP = "\u200b"


class TypedNameDuplicateTests(BreakerBase):
    def test_typed_name_copy_of_roster_case_refused(self):
        status, _h, _b = self.injury(description="alpha640 case")
        self.assertTrue(status.startswith("303"), status)
        # Same person typed by name (respelled), same date/description:
        # must not double-count the log and rates.
        _s, _h, body = self.injury(
            worker_employee_id="",
            employee_name=f"river{ZWSP}  worker",
            description="alpha640 case",
        )
        self.assertIn("already recorded", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*), SUM(recordable) FROM incidents"), [(1, 1)]
        )
        # Confirm without a reason is still refused.
        _s, _h, body = self.injury(
            worker_employee_id="",
            employee_name="River Worker",
            description="alpha640 case",
            confirm_separate_case="1",
        )
        self.assertIn("reason", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])
        # Genuinely separate, confirmed with a reason: saved, audited.
        status, _h, _b = self.injury(
            worker_employee_id="",
            employee_name="River Worker",
            description="alpha640 case",
            confirm_separate_case="1",
            separate_case_reason="Second alpha640, other hand, same day",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(2,)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE "
                "entity='incident' AND entity_id=2 AND "
                "detail LIKE '%Second alpha640%'"
            ),
            [(1,)],
        )

    def test_roster_copy_of_typed_name_case_refused(self):
        status, _h, _b = self.injury(
            worker_employee_id="",
            employee_name="River Worker",
            description="beta640 case",
        )
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.injury(description="beta640 case")
        self.assertIn("already recorded", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])

    def test_edit_typed_name_case_into_roster_copy_refused(self):
        status, _h, _b = self.injury(description="gamma640 case")
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.injury(
            worker_employee_id="",
            employee_name="River Worker",
            description="delta640 case",
        )
        self.assertTrue(status.startswith("303"), status)
        fields = {
            "worker_employee_id": "",
            "employee_name": "River Worker",
            "site_id": str(self.riv),
            "incident_date": "2027-01-10",
            "learned_date": "2027-01-10",
            "location": "Slab",
            "description": "gamma640 case",
            "body_part": "arm",
            "object_substance": "tool",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "2",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        _s, _h, body = self.c.post("/incidents/2/edit", fields)
        self.assertIn("already recorded", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT description FROM incidents ORDER BY id"),
            [("gamma640 case",), ("delta640 case",)],
        )

    def test_same_name_different_employee_ids_not_blocked(self):
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nR002,River Worker,Hand,"
            "Riverside Tower,2027-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r2.csv", roster.encode())},
        )
        status, _h, _b = self.injury(description="epsilon640 case")
        self.assertTrue(status.startswith("303"), status)
        # A different roster worker who happens to share the name.
        status, _h, _b = self.injury(
            worker_employee_id="R002", description="epsilon640 case"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(2,)])
