"""Timed checks during a hot-work fire watch (1926.352).

Hand calculation first: work ended 10:00, manager-entered watch
60 minutes, so watch until 11:00. Checks clear 10:15, clear
10:30, smoke_or_fire 10:45: standing 3, clear 2, alarm 1, last
check 10:45, 45 minutes after work ended. Sign-off at 11:00 is
refused while the latest standing check is an alarm; a clear
check at 11:00 makes standing 4, clear 3, alarm 1, and sign-off
at 11:05 succeeds. Blank result, a check before work ended, a
duplicate moment+checker, an alarm without a note, and a check
after sign-off are refused and save nothing. Withdrawing the
alarm check (reason) leaves standing 3, clear 3, alarm 0;
restoring it brings alarm 1 back.
"""

import csv
import io

from tests.test_fire_watch2982 import FireWatch2982Tests


class FireWatchChecks3181Tests(FireWatch2982Tests):
    def test_checks_counts_alarm_blocks_signoff_export(self) -> None:
        self.post_ok(
            "/companies",
            {
                "name": "OWN2982",
                "kind": "own",
                "contact": "c3181",
                "scope": "site work",
            },
        )
        self.issue("HW1-3181", "hot_work", "2027-04-15T10:00")
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW1-3181",
                "watcher": "Mona3181",
                "work_ended_at": "2027-04-15 10:00",
                "watch_minutes": "60",
            },
        )
        fw = self.sql("SELECT id FROM fire_watches")[0][0]
        detail = f"/fire-watch/{fw}"

        def check(at: str, result: str, note: str = "") -> dict[str, str]:
            return {
                "form": "record_check",
                "checked_at": at,
                "checked_by": "Mona3181",
                "result": result,
                "note": note,
            }

        # Refusals save nothing.
        self.post_refused(detail, check("2027-04-15 10:15", ""), "result is empty")
        self.post_refused(
            detail, check("2027-04-15 09:59", "clear"), "before work ended"
        )
        self.post_refused(
            detail,
            check("2027-04-15 10:45", "smoke_or_fire"),
            "note is empty",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watch_checks"), [(0,)])

        self.post_ok(detail, check("2027-04-15 10:15", "clear"))
        self.post_refused(
            detail, check("2027-04-15 10:15", "clear"), "already recorded"
        )
        self.post_ok(detail, check("2027-04-15 10:30", "clear"))
        self.post_ok(
            detail,
            check("2027-04-15 10:45", "smoke_or_fire", "=smoke in lagging3181"),
        )
        body = self.get_ok(detail)
        self.assertIn("standing checks: 3", body)
        self.assertIn("clear: 2", body)
        self.assertIn("smoke or fire: 1", body)
        self.assertIn("last check 2027-04-15 10:45", body)
        self.assertIn("45 minutes after work ended", body)

        # Latest standing check is an alarm: sign-off refused.
        self.post_refused(
            detail,
            {
                "form": "complete",
                "completed_at": "2027-04-15 11:00",
                "completed_by": "Mona3181",
            },
            "smoke or fire",
        )
        self.post_ok(detail, check("2027-04-15 11:00", "clear", "area rechecked"))
        body = self.get_ok(detail)
        self.assertIn("standing checks: 4", body)
        self.assertIn("clear: 3", body)
        self.post_ok(
            detail,
            {
                "form": "complete",
                "completed_at": "2027-04-15 11:05",
                "completed_by": "Mona3181",
            },
        )
        self.post_refused(detail, check("2027-04-15 11:10", "clear"), "signed off")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watch_checks"), [(4,)])

        # Withdraw / restore the alarm check with a reason.
        alarm = self.sql(
            "SELECT id FROM fire_watch_checks WHERE result='smoke_or_fire'"
        )[0][0]
        reason = {
            "check_id": str(alarm),
            "reason": "steam3181",
            "actor": "Layla3181",
            "event_date": "2027-04-15",
        }
        self.post_ok(detail, {"form": "withdraw_check", **reason})
        body = self.get_ok(detail)
        self.assertIn("standing checks: 3", body)
        self.assertIn("smoke or fire: 0", body)
        self.post_ok(detail, {"form": "restore_check", **reason})
        body = self.get_ok(detail)
        self.assertIn("standing checks: 4", body)
        self.assertIn("smoke or fire: 1", body)

        status, _h, text = self.c.request("GET", f"{detail}/checks.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertIn("'=smoke in lagging3181", [c for r in rows for c in r])
