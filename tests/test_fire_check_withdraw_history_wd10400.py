"""Fire-watch check withdraw/restore stay in history (wd10400).

Hand calculation first (today 2027-04-15): work ended 10:00, watch
45 minutes, until 10:45. Checks clear 10:15 and smoke_or_fire 10:30:
standing 2, clear 1, alarm 1. Withdraw the alarm check (entered
twice10400, Mona10400): standing 1, alarm 0. Restore it (round
confirmed10400, Omar10400): standing 2, alarm 1 once, both events
named on the detail screen and in checks.csv. Withdraw again (wrong
watch10400, Layla10400): standing 1, all three events named.
"""

import csv
import io

from tests.test_fire_watch2982 import FireWatch2982Tests


class FireCheckWithdrawHistoryWd10400Tests(FireWatch2982Tests):
    def test_withdraw_restore_events_stay_named(self) -> None:
        self.post_ok(
            "/companies",
            {
                "name": "OWN2982",
                "kind": "own",
                "contact": "c10400",
                "scope": "site work",
            },
        )
        self.issue("HW1-10400", "hot_work", "2027-04-15T10:00")
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW1-10400",
                "watcher": "Mona10400",
                "work_ended_at": "2027-04-15 10:00",
                "watch_minutes": "45",
            },
        )
        fw = self.sql("SELECT id FROM fire_watches")[0][0]
        detail = f"/fire-watch/{fw}"
        for at, result, note in (
            ("2027-04-15 10:15", "clear", ""),
            ("2027-04-15 10:30", "smoke_or_fire", "smoke in lagging10400"),
        ):
            self.post_ok(
                detail,
                {
                    "form": "record_check",
                    "checked_at": at,
                    "checked_by": "Mona10400",
                    "result": result,
                    "note": note,
                },
            )
        body = self.get_ok(detail)
        self.assertIn("standing checks: 2", body)
        self.assertIn("smoke or fire: 1", body)

        alarm = self.sql(
            "SELECT id FROM fire_watch_checks WHERE result='smoke_or_fire'"
        )[0][0]

        def move(form: str, reason: str, actor: str) -> None:
            self.post_ok(
                detail,
                {
                    "form": form,
                    "check_id": str(alarm),
                    "reason": reason,
                    "actor": actor,
                    "event_date": "2027-04-15",
                },
            )

        move("withdraw_check", "entered twice10400", "Mona10400")
        body = self.get_ok(detail)
        self.assertIn("standing checks: 1", body)
        self.assertIn("smoke or fire: 0", body)

        move("restore_check", "round confirmed10400", "Omar10400")
        body = self.get_ok(detail)
        self.assertIn("standing checks: 2", body)
        self.assertIn("smoke or fire: 1", body)
        self.assertIn("entered twice10400", body)
        self.assertIn("round confirmed10400", body)

        status, _h, text = self.c.request("GET", f"{detail}/checks.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 2)
        alarm_row = next(r for r in rows if r["result"] == "smoke_or_fire")
        self.assertEqual(alarm_row["status"], "standing")
        self.assertIn("entered twice10400", alarm_row["correction_note"])
        self.assertIn("round confirmed10400", alarm_row["correction_note"])
        self.assertEqual(alarm_row["withdraw_reason"], "")

        move("withdraw_check", "wrong watch10400", "Layla10400")
        body = self.get_ok(detail)
        self.assertIn("standing checks: 1", body)
        for reason in (
            "entered twice10400",
            "round confirmed10400",
            "wrong watch10400",
        ):
            self.assertIn(reason, body)
        status, _h, text = self.c.request("GET", f"{detail}/checks.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(text)))
        alarm_row = next(r for r in rows if r["result"] == "smoke_or_fire")
        self.assertEqual(alarm_row["status"], "withdrawn")
        self.assertIn("wrong watch10400", alarm_row["withdraw_reason"])
        for reason in (
            "entered twice10400",
            "round confirmed10400",
            "wrong watch10400",
        ):
            self.assertIn(reason, alarm_row["correction_note"])
