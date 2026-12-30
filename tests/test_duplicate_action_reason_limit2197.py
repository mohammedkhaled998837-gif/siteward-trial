"""A confirmed separate action's written reason is capped like every
other reason in the program, on create and on edit."""

from tests.test_breaker_fixes import BreakerBase


class DuplicateActionReasonLimitTests(BreakerBase):
    def _action(self, **extra):
        fields = {
            "title": "Guard edge2197",
            "site_id": str(self.riv),
            "owner": "Karim2197",
            "due_date": "2027-03-20",
        }
        fields.update(extra)
        return self.c.post("/actions/new", fields)

    def _edit(self, action_id, **extra):
        fields = {
            "title": "Guard edge2197",
            "description": "",
            "site_id": str(self.riv),
            "owner": "Karim2197",
            "due_date": "2027-03-20",
        }
        fields.update(extra)
        return self.c.post(f"/actions/{action_id}/edit", fields)

    def test_create_reason_over_limit_refused_at_limit_records(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        audit_before = self.sql("SELECT COUNT(*) FROM audit_log")
        _s, _h, body = self._action(
            confirm_duplicate_action="1",
            duplicate_action_reason="x" * 10001,
        )
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit_log"), audit_before)
        status, _h, _b = self._action(
            confirm_duplicate_action="1",
            duplicate_action_reason="y" * 10000,
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(2,)])
        details = self.sql(
            "SELECT detail FROM audit_log WHERE event='separate action confirmed'"
        )
        self.assertEqual(len(details), 1)
        self.assertTrue(details[0][0].endswith("y" * 10000))

    def test_edit_reason_over_limit_refused_ordinary_records(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self._action(title="Paint rail2197")
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self._edit(
            2,
            confirm_duplicate_action="1",
            duplicate_action_reason="x" * 10001,
        )
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=2"),
            [("Paint rail2197",)],
        )
        status, _h, _b = self._edit(
            2,
            confirm_duplicate_action="1",
            duplicate_action_reason="Second rail2197, same guard",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=2"),
            [("Guard edge2197",)],
        )
