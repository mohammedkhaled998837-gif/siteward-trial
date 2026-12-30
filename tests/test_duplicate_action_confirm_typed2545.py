"""The duplicate-action confirmation is a tick-box: it sends "1"
when ticked and nothing when not. A typed value other than "1"
("0", "no", "banana") is the opposite of a confirmation and must be
refused by name on create and on edit, never counted as ticked."""

from tests.test_breaker_fixes import BreakerBase


class DuplicateActionConfirmTypedTests(BreakerBase):
    def _action(self, **extra):
        fields = {
            "title": "Guard edge2545",
            "site_id": str(self.riv),
            "owner": "Karim2545",
            "due_date": "2027-03-20",
        }
        fields.update(extra)
        return self.c.post("/actions/new", fields)

    def _edit(self, action_id, **extra):
        fields = {
            "title": "Guard edge2545",
            "description": "",
            "site_id": str(self.riv),
            "owner": "Karim2545",
            "due_date": "2027-03-20",
        }
        fields.update(extra)
        return self.c.post(f"/actions/{action_id}/edit", fields)

    def _count(self):
        return self.sql("SELECT COUNT(*) FROM actions")[0][0]

    def test_create_typed_confirmation_other_than_1_refused_named(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self._action(title="Paint rail2545")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._count(), 2)
        for typed in ("0", "no", "banana"):
            _s, _h, body = self._action(
                confirm_duplicate_action=typed,
                duplicate_action_reason="Second rail2545, same guard",
            )
            self.assertIn("confirmation", body.lower())
            self.assertIn(f"&#x27;{typed}&#x27;", body)
            self.assertEqual(self._count(), 2)
        # Absent stays unticked: the existing refusal names the
        # identical action and saves nothing.
        _s, _h, body = self._action(
            duplicate_action_reason="Second rail2545, same guard"
        )
        self.assertIn("identical open action already exists", body)
        self.assertEqual(self._count(), 2)
        # A real tick with a reason still records the separate work.
        status, _h, _b = self._action(
            confirm_duplicate_action="1",
            duplicate_action_reason="Second rail2545, same guard",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._count(), 3)
        details = self.sql(
            "SELECT detail FROM audit_log WHERE event='separate action confirmed'"
        )
        self.assertEqual(len(details), 1)

    def test_edit_typed_confirmation_other_than_1_refused_named(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self._action(title="Paint rail2545")
        self.assertTrue(status.startswith("303"), status)
        for typed in ("0", "no"):
            _s, _h, body = self._edit(
                2,
                confirm_duplicate_action=typed,
                duplicate_action_reason="Second rail2545, same guard",
            )
            self.assertIn("confirmation", body.lower())
            self.assertIn(f"&#x27;{typed}&#x27;", body)
            self.assertEqual(
                self.sql("SELECT title FROM actions WHERE id=2"),
                [("Paint rail2545",)],
            )
        status, _h, _b = self._edit(
            2,
            confirm_duplicate_action="1",
            duplicate_action_reason="Second rail2545, same guard",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=2"),
            [("Guard edge2545",)],
        )
