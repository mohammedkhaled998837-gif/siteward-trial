"""Breaker491 defect B: an open action spelled with zero-width, case,
NFD or extra-space variants is the same action, not a second one."""

import unicodedata

from tests.test_breaker_fixes import BreakerBase

ZWSP = "\u200b"


class ActionDuplicateIdentityTests(BreakerBase):
    def _action(self, **extra):
        fields = {
            "title": "Guardrails529 café edge",
            "site_id": str(self.riv),
            "owner": "Karim529",
            "due_date": "2027-01-20",
        }
        fields.update(extra)
        return self.c.post("/actions/new", fields)

    def test_variants_refused_named_confirm_with_reason(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        variants = [
            {"title": f"Guard{ZWSP}rails529 café edge", "owner": f"Karim{ZWSP}529"},
            {"title": "GUARDRAILS529 CAFÉ EDGE", "owner": "karim529"},
            {"title": unicodedata.normalize("NFD", "Guardrails529 café edge")},
            {"title": "  Guardrails529   café   edge  ", "owner": " Karim529 "},
        ]
        for variant in variants:
            _s, _h, body = self._action(**variant)
            self.assertIn("already exists", body, variant)
            self.assertIn("action #1", body, variant)
            self.assertIn("Nothing was saved", body, variant)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        # Confirm without a reason is still refused.
        _s, _h, body = self._action(
            title=f"Guard{ZWSP}rails529 café edge", confirm_duplicate_action="1"
        )
        self.assertIn("reason", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        # Genuinely separate work, confirmed with a reason: saved once,
        # stored without the invisible character.
        status, _h, _b = self._action(
            title=f"Guard{ZWSP}rails529 café edge",
            owner=f"Karim{ZWSP}529",
            confirm_duplicate_action="1",
            duplicate_action_reason="Second bay529, same work",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT title, owner FROM actions ORDER BY id"),
            [
                ("Guardrails529 café edge", "Karim529"),
                ("Guardrails529 café edge", "Karim529"),
            ],
        )

    def test_invisible_only_title_or_owner_refused(self):
        for variant in ({"title": ZWSP * 3}, {"owner": ZWSP}):
            _s, _h, body = self._action(**variant)
            self.assertIn("required", body, variant)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])

    def test_variant_on_other_due_date_is_not_duplicate(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self._action(
            title=f"Guard{ZWSP}rails529 café edge", due_date="2027-01-21"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(2,)])
