"""Inspection plan: fixture February 2027, 27=23+2+2."""

from tests.test_quarter_month import QuarterBase


class PlanBase(QuarterBase):
    def setUp(self):
        super().setUp()
        self.make_site("Riverside Tower")
        self.make_site("North Depot")
        self.riv = self.site_id("Riverside Tower")
        self.north = self.site_id("North Depot")

    def item(self, **kw):
        f = {
            "site_id": str(self.riv),
            "area": "Whole site",
            "title": "General site inspection",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "0",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "working",
            "owner": "Layla Mansour",
            "competence_recorded": "yes",
            "active_from": "2027-02-01",
            "active_to": "2027-02-28",
            "plan_version": "1",
            "shift_duty_cover": "",
        }
        f.update(kw)
        return self.c.post("/plan/items", f)

    def fixture_items(self):
        self.assertTrue(self.item()[0].startswith("303"))
        self.assertTrue(
            self.item(
                area="Excavation E1",
                title="Excavation and protective systems",
                item_type="excavation",
                basis="29 CFR 1926.651(k)(1)",
                frequency_kind="daily",
                owner="Omar Haddad",
                active_to="2027-02-12",
            )[0].startswith("303")
        )
        self.assertTrue(
            self.item(
                site_id=str(self.north),
                area="Scaffold S1",
                title="Scaffold and components",
                item_type="scaffold",
                basis="29 CFR 1926.451(f)(3)",
                frequency_kind="each_shift",
                owner="Mona Sameh",
                active_from="2027-02-15",
                active_to="2027-02-26",
            )[0].startswith("303")
        )
        self.assertTrue(
            self.item(
                site_id=str(self.north),
                area="Crane C1",
                title="Crane monthly inspection",
                item_type="crane",
                basis="29 CFR 1926.1412(e)",
                frequency_kind="monthly",
                anchor_date="2027-02-19",
                owner="Omar Haddad",
                shift_duty_cover="elsewhere",
            )[0].startswith("303")
        )
        self.assertTrue(
            self.item(
                area="Materials yard",
                title="Housekeeping and materials",
                frequency_kind="every_n",
                interval_days="14",
                anchor_date="2027-02-03",
                calendar="calendar",
            )[0].startswith("303")
        )


class FixtureTests(PlanBase):
    def test_february_27_idempotent_and_summary(self):
        self.fixture_items()
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("27 generated", body)
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("0 generated", body)
        self.assertIn("27 already existed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(27,)])
        # Apply hand-counted outcomes.
        rows = self.sql(
            "SELECT o.id,o.due_date,i.title FROM plan_occurrences o "
            "JOIN plan_items i ON i.id=o.item_id ORDER BY o.due_date,o.id"
        )
        for oid, due, title in rows:
            if (title.startswith("Excavation") and due == "2027-02-10") or (
                title.startswith("Housekeeping") and due == "2027-02-17"
            ):
                self.c.post(f"/plan/occurrences/{oid}/missed", {"reason": "escalated"})
            else:
                done = due
                if title.startswith("General") and due == "2027-02-08":
                    done = "2027-02-09"
                if title.startswith("Crane"):
                    done = "2027-02-22"
                self.c.post(
                    f"/plan/occurrences/{oid}/complete",
                    {
                        "completed_date": done,
                        "completed_by": "Owner",
                        "equipment_decision": "not used 19-22 Feb",
                    },
                )
        _s, _h, body = self.c.request("GET", "/plan?month=2027-02&as_of=2027-02-28")
        for text in (
            "27 = 23 + 2 + 2 + 0 + 0 + 0",
            "25/27 = 92.59%",
            "23/27 = 85.19%",
            "14/16 = 87.50%",
            "11/11 = 100.00%",
            "does not cover the shift duty",
        ):
            self.assertIn(text, body)

    def test_floor_and_competence_refused_by_type_not_label(self):
        _s, _h, body = self.item(
            area="Excavation E1",
            item_type="excavation",
            basis="owner",
            frequency_kind="weekly",
        )
        self.assertIn("1926.651(k)(1)", body)
        self.assertIn("Nothing was saved", body)
        _s, _h, body = self.item(
            area="Scaffold S1",
            item_type="scaffold",
            frequency_kind="each_shift",
            competence_recorded="no",
        )
        self.assertIn("1926.451(f)(3)", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])

    def test_cancel_move_event_and_two_shifts(self):
        self.item()  # weekly Mondays Feb: 4
        self.item(
            area="Crane C1",
            title="Crane shift visual",
            item_type="crane",
            basis="29 CFR 1926.1412(d)",
            frequency_kind="each_shift",
            shifts_per_day="2",
            active_from="2027-02-08",
            active_to="2027-02-08",
            owner="Omar Haddad",
        )
        self.c.post("/plan/generate", {"month": "2027-02"})
        # 4 weekly + 2 shifts
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(6,)])
        oid = self.sql("SELECT id FROM plan_occurrences ORDER BY due_date,id LIMIT 1")[
            0
        ][0]
        self.c.post(f"/plan/occurrences/{oid}/cancel", {"reason": "area closed"})
        _s, _h, body = self.c.request("GET", "/plan?month=2027-02&as_of=2027-02-28")
        self.assertIn("denominator 5", body)
        self.assertIn("area closed", body)
        # Restore is the undo path.
        self.c.post(f"/plan/occurrences/{oid}/restore", {"reason": "area reopened"})
        # Move then complete late against original.
        self.c.post(
            f"/plan/occurrences/{oid}/move",
            {"display_due": "2027-02-03", "reason": "rain"},
        )
        self.c.post(
            f"/plan/occurrences/{oid}/complete",
            {"completed_date": "2027-02-03", "completed_by": "Layla Mansour"},
        )
        _s, _h, body = self.c.request("GET", "/plan?month=2027-02&as_of=2027-02-28")
        self.assertIn("late 2 days", body)
        # Event-triggered occurrence.
        item_id = self.sql("SELECT id FROM plan_items ORDER BY id LIMIT 1")[0][0]
        self.c.post(
            f"/plan/items/{item_id}/event",
            {"due_date": "2027-02-09", "trigger": "rainstorm"},
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM plan_occurrences WHERE trigger='rainstorm'"),
            [(1,)],
        )
