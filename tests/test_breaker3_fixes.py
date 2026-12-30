"""Guarded transitions and empty-field refusals.

B1 plan occurrence transitions guarded after the first; B2 empty
topic/standard/trainer/evidence training cells are line errors;
B3 repeated training withdraw refused naming the existing reason.
Fixture February 2027 plan stays 27=23+2+2 (test_inspection_plan).
"""

import threading

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_inspection_plan import PlanBase
from tests.test_training_permits import TrainingPermitsBase

HEADER = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
    "trigger_event,trigger_date,evidence\n"
)


def training_row(
    rid="X01",
    topic="fall protection",
    standard="1926.503",
    trainer="Competent Person A",
    evidence="signed record",
):
    return f"{rid},W01,{topic},{standard},2026-05-10,{trainer},trigger,,,,{evidence}\n"


class PlanTransitionTests(PlanBase):
    def one_occurrence(self):
        self.assertTrue(self.item()[0].startswith("303"))
        self.c.post("/plan/generate", {"month": "2027-02"})
        return self.sql("SELECT id FROM plan_occurrences ORDER BY due_date,id LIMIT 1")[
            0
        ][0]

    def state(self, oid):
        return self.sql(
            "SELECT status,completed_date,completed_by,cancel_reason "
            "FROM plan_occurrences WHERE id=?",
            (oid,),
        )[0]

    def test_terminal_states_refuse_further_transitions(self):
        oid = self.one_occurrence()
        s, _h, _b = self.c.post(
            f"/plan/occurrences/{oid}/complete",
            {"completed_date": "2027-02-01", "completed_by": "Layla"},
        )
        self.assertTrue(s.startswith("303"), s)
        for verb, fields in (
            ("cancel", {"reason": "area closed"}),
            ("missed", {"reason": "escalated"}),
            ("move", {"display_due": "2027-02-03", "reason": "rain"}),
        ):
            s, _h, body = self.c.post(f"/plan/occurrences/{oid}/{verb}", fields)
            self.assertFalse(s.startswith("303"), (verb, s))
            self.assertIn("completed", body)
            self.assertIn("Nothing was saved", body)
        self.assertEqual(self.state(oid), ("completed", "2027-02-01", "Layla", ""))
        # Restore with a reason is the named way back, clearing the
        # completion it undoes.
        s, _h, _b = self.c.post(
            f"/plan/occurrences/{oid}/restore", {"reason": "completed in error"}
        )
        self.assertTrue(s.startswith("303"), s)
        self.assertEqual(self.state(oid), ("open", "", "", ""))
        # Restoring an open occurrence is refused, naming its state.
        s, _h, body = self.c.post(
            f"/plan/occurrences/{oid}/restore", {"reason": "again"}
        )
        self.assertFalse(s.startswith("303"), s)
        self.assertIn("open", body)
        # Cancelled: complete/missed/move refused until restored.
        self.c.post(f"/plan/occurrences/{oid}/cancel", {"reason": "area closed"})
        for verb, fields in (
            ("complete", {"completed_date": "2027-02-01", "completed_by": "Layla"}),
            ("missed", {"reason": "escalated"}),
            ("cancel", {"reason": "twice"}),
        ):
            s, _h, body = self.c.post(f"/plan/occurrences/{oid}/{verb}", fields)
            self.assertFalse(s.startswith("303"), (verb, s))
            self.assertIn("cancelled", body)
        self.assertEqual(self.state(oid), ("cancelled", "", "", "area closed"))
        self.c.post(f"/plan/occurrences/{oid}/restore", {"reason": "area reopened"})
        # Missed: complete/cancel refused until restored.
        self.c.post(f"/plan/occurrences/{oid}/missed", {"reason": "escalated"})
        for verb, fields in (
            ("complete", {"completed_date": "2027-02-01", "completed_by": "Layla"}),
            ("cancel", {"reason": "area closed"}),
        ):
            s, _h, body = self.c.post(f"/plan/occurrences/{oid}/{verb}", fields)
            self.assertFalse(s.startswith("303"), (verb, s))
            self.assertIn("missed", body)
        self.assertEqual(self.state(oid), ("missed", "", "", "escalated"))

    def test_concurrent_transitions_one_winner(self):
        oid = self.one_occurrence()
        attempts = [
            ("complete", {"completed_date": "2027-02-08", "completed_by": "Layla"}),
            ("cancel", {"reason": "area closed"}),
            ("missed", {"reason": "escalated"}),
        ]
        results = []

        def run(verb, fields):
            client = Client(SitewardApp(self.db))
            status, _h, _b = client.post(f"/plan/occurrences/{oid}/{verb}", fields)
            results.append((verb, status))

        threads = [threading.Thread(target=run, args=a) for a in attempts]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        winners = [v for v, s in results if s.startswith("303")]
        self.assertEqual(len(winners), 1, results)
        status, done_date, _by, reason = self.state(oid)
        self.assertEqual(
            status,
            {"complete": "completed", "cancel": "cancelled", "missed": "missed"}[
                winners[0]
            ],
        )
        # Never a completed row carrying a cancel reason, or the
        # reverse.
        if status == "completed":
            self.assertEqual(reason, "")
        else:
            self.assertEqual(done_date, "")


class TrainingEmptyCellTests(TrainingPermitsBase):
    def upload_text(self, text):
        return self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t.csv", text.encode())},
        )

    def test_empty_topic_standard_trainer_evidence_all_named(self):
        text = (
            HEADER
            + training_row("X01", topic="")
            + training_row("X02", standard="")
            + training_row("X03", trainer="  ")
            + training_row("X04", evidence="")
            + training_row("X05", topic="", evidence="")
        )
        _s, _h, body = self.upload_text(text)
        self.assertIn("0 imported", body)
        for line, field in (
            (2, "topic"),
            (3, "standard"),
            (4, "trainer_or_evaluator"),
            (5, "evidence"),
            (6, "topic"),
            (6, "evidence"),
        ):
            self.assertIn(f"Line {line}: {field} is empty", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(0,)])

    def test_all_wrong_file_reports_empty_topic_line(self):
        text = (
            HEADER
            + training_row("X01", topic="")
            + training_row("X02").replace("W01", "W99")
        )
        _s, _h, body = self.upload_text(text)
        self.assertIn("0 imported", body)
        self.assertIn("Line 2: topic is empty", body)
        self.assertIn("Line 3:", body)

    def test_second_withdraw_refused_naming_existing_reason(self):
        self.upload("/training/import", "training.csv")
        rid = self.sql("SELECT id FROM training_records WHERE record_id='T03'")[0][0]
        s, _h, _b = self.c.post(
            f"/training/{rid}/withdraw", {"reason": "entered twice"}
        )
        self.assertTrue(s.startswith("303"), s)
        s, _h, body = self.c.post(
            f"/training/{rid}/withdraw", {"reason": "another reason"}
        )
        self.assertFalse(s.startswith("303"), s)
        self.assertIn("already withdrawn", body.lower())
        self.assertIn("entered twice", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn,withdraw_reason FROM training_records WHERE id=?",
                (rid,),
            ),
            [(1, "entered twice")],
        )
        # Only the winning withdraw is in the audit history.
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='training' "
                "AND entity_id=? AND event='withdrawn'",
                (str(rid),),
            ),
            [(1,)],
        )

    def test_concurrent_withdraw_one_winner(self):
        self.upload("/training/import", "training.csv")
        rid = self.sql("SELECT id FROM training_records WHERE record_id='T03'")[0][0]
        results = []

        def run(i):
            client = Client(SitewardApp(self.db))
            status, _h, _b = client.post(
                f"/training/{rid}/withdraw", {"reason": f"dup {i}"}
            )
            results.append(status)

        threads = [threading.Thread(target=run, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        winners = [s for s in results if s.startswith("303")]
        self.assertEqual(len(winners), 1, results)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='training' "
                "AND entity_id=? AND event='withdrawn'",
                (str(rid),),
            ),
            [(1,)],
        )
