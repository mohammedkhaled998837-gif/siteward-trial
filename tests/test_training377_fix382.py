"""Breaker377 training defects (task 382): record_id identity
variants, ZWSP topic renewal supersede, chronology/kind consistency,
huge evidence. Permit defects from 377 are a separate sheet."""

from datetime import date

from tests.test_training_permits import TrainingPermitsBase

ZW = "\u200b"


def row(
    rid,
    worker="W01",
    topic="Crane382",
    std="1926.1427",
    td="2030-01-10",
    kind="osha_calendar",
    exp="2035-01-10",
    trig="",
    trigdate="",
    ev="cert382",
    trainer="T382",
):
    return (
        f"{rid},{worker},{topic},{std},{td},{trainer},{kind},"
        f"{exp},{trig},{trigdate},{ev}\n"
    )


class Training377FixTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # After every training date below: one after today is refused.
        self.c.app.today_fn = lambda: date(2032, 2, 10)
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def count(self):
        return self.sql("SELECT COUNT(*) FROM training_records")[0][0]

    def test_record_id_case_zwsp_variants_refused_named(self):
        _s, _h, body = self.upload_training(row("TR382"))
        self.assertIn("1 imported", body)
        for variant in ("tr382", "TR" + ZW + "382", " TR382 "):
            _s, _h, body = self.upload_training(
                row(variant, td="2031-01-10", exp="2036-01-10")
            )
            self.assertIn("0 imported", body, variant)
            self.assertIn("TR382", body)
            self.assertEqual(self.count(), 1)
        # Variant pair inside one file: second line refused by name.
        _s, _h, body = self.upload_training(
            row("TR382-A", worker="W02"), row("tr382-a", worker="W02")
        )
        self.assertIn("0 imported", body)
        self.assertIn("Line 3:", body)
        self.assertEqual(self.count(), 1)

    def test_zwsp_topic_renewal_supersedes_one_active(self):
        self.upload_training(row("TR382"))
        _s, _h, body = self.upload_training(
            row(
                "TR382-R", topic="Crane" + ZW + "382", td="2032-01-10", exp="2037-01-10"
            )
        )
        self.assertIn("1 imported", body)
        self.assertEqual(
            self.sql(
                "SELECT record_id, topic, superseded_by "
                "FROM training_records ORDER BY record_id"
            ),
            [("TR382", "Crane382", "TR382-R"), ("TR382-R", "Crane382", "")],
        )

    def test_far_future_training_date_refused_named(self):
        _s, _h, body = self.upload_training(
            row(
                "TR382-FUT",
                worker="W02",
                topic="Fork382",
                std="1910.178",
                td="2099-01-10",
                exp="2104-01-10",
            )
        )
        self.assertIn("0 imported", body)
        self.assertIn("2099-01-10", body)
        self.assertEqual(self.count(), 0)

    def test_trigger_date_before_training_refused_named(self):
        _s, _h, body = self.upload_training(
            row(
                "TR382-TRIG",
                worker="W02",
                topic="Fall382",
                std="1926.503",
                td="2032-02-10",
                kind="trigger",
                exp="",
                trig="near miss",
                trigdate="2030-01-01",
            )
        )
        self.assertIn("0 imported", body)
        self.assertIn("2030-01-01", body)
        self.assertIn("2032-02-10", body)
        self.assertEqual(self.count(), 0)

    def test_huge_evidence_refused_named_limit(self):
        _s, _h, body = self.upload_training(
            row(
                "TR382-HUGE",
                worker="W03",
                topic="Resp382",
                std="1910.134",
                ev="x" * 100000,
            )
        )
        self.assertIn("0 imported", body)
        self.assertIn("100000", body)
        self.assertIn("10000", body)
        self.assertEqual(self.count(), 0)
        # Exactly at the limit is stored whole.
        _s, _h, body = self.upload_training(
            row(
                "TR382-MAX",
                worker="W03",
                topic="Resp382",
                std="1910.134",
                ev="y" * 10000,
            )
        )
        self.assertIn("1 imported", body)
        self.assertEqual(
            self.sql("SELECT LENGTH(evidence) FROM training_records"), [(10000,)]
        )

    def test_calendar_kind_without_expiry_refused_named(self):
        for kind in ("osha_calendar", "card_expiry", "owner_review"):
            _s, _h, body = self.upload_training(
                row("TR382-NOEXP", worker="W03", kind=kind, exp="")
            )
            self.assertIn("0 imported", body, kind)
            self.assertIn(kind, body)
            self.assertEqual(self.count(), 0)

    def test_trigger_kind_with_expiry_refused_named(self):
        _s, _h, body = self.upload_training(
            row(
                "TR382-XKIND",
                worker="W04",
                topic="Fall382",
                std="1926.503",
                kind="trigger",
                exp="2033-01-10",
                trig="observed",
                trigdate="2030-06-01",
            )
        )
        self.assertIn("0 imported", body)
        self.assertIn("trigger", body)
        self.assertIn("2033-01-10", body)
        self.assertEqual(self.count(), 0)
        # Trigger event and date go together, or both empty.
        _s, _h, body = self.upload_training(
            row(
                "TR382-XKIND",
                worker="W04",
                topic="Fall382",
                std="1926.503",
                kind="trigger",
                exp="",
                trig="observed",
            )
        )
        self.assertIn("0 imported", body)
        self.assertIn("trigger_date", body)
        self.assertEqual(self.count(), 0)
        _s, _h, body = self.upload_training(
            row(
                "TR382-XKIND",
                worker="W04",
                topic="Fall382",
                std="1926.503",
                kind="trigger",
                exp="",
            )
        )
        self.assertIn("1 imported", body)
