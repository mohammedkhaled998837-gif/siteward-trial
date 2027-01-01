"""A fire watch is never signed off before its latest standing check.

Hand calculation first (today 2027-04-15): work ended 10:00,
watch 30 minutes until 10:30. Clear check A at 10:45 stands
(standing 1); clear check B at 10:50 is withdrawn (standing 1,
withdrawn 1). Signing off at 10:35 is after until but before
the latest standing check 10:45, so it is refused naming both
moments and completed_at stays empty. Signing off exactly at
10:45 stands. Correcting A to 10:50 and restoring B at 10:50
are both after that sign-off and are refused naming both
moments; A stays 10:45, B stays withdrawn, standing stays 1.
"""

from tests.test_fire_watch2982 import FireWatch2982Tests


class FireWatchSignoffBeforeCheckWatchdog1050s13Tests(FireWatch2982Tests):
    def test_signoff_before_latest_standing_check_refused(self) -> None:
        self.post_ok(
            "/companies",
            {
                "name": "OWN2982",
                "kind": "own",
                "contact": "c1050s13",
                "scope": "site work",
            },
        )
        self.issue("HW-1050S13", "hot_work", "2027-04-15T10:00")
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-1050S13",
                "watcher": "Mona1050S13",
                "work_ended_at": "2027-04-15 10:00",
                "watch_minutes": "30",
            },
        )
        fw = self.sql("SELECT id FROM fire_watches")[0][0]
        detail = f"/fire-watch/{fw}"

        def check(at: str, by: str) -> dict[str, str]:
            return {
                "form": "record_check",
                "checked_at": at,
                "checked_by": by,
                "result": "clear",
                "note": "",
            }

        self.post_ok(detail, check("2027-04-15 10:45", "Mona1050S13"))
        self.post_ok(detail, check("2027-04-15 10:50", "Omar1050S13"))
        body = self.get_ok(detail)
        self.assertIn("standing checks: 2", body)

        check_a = self.sql(
            "SELECT id FROM fire_watch_checks WHERE checked_by='Mona1050S13'"
        )[0][0]
        check_b = self.sql(
            "SELECT id FROM fire_watch_checks WHERE checked_by='Omar1050S13'"
        )[0][0]
        reason = {
            "reason": "entered twice1050s13",
            "actor": "Layla1050S13",
            "event_date": "2027-04-15",
        }
        self.post_ok(
            detail, {"form": "withdraw_check", "check_id": str(check_b), **reason}
        )
        body = self.get_ok(detail)
        self.assertIn("standing checks: 1", body)

        self.post_refused(
            detail,
            {
                "form": "complete",
                "completed_at": "2027-04-15 10:35",
                "completed_by": "Omar1050S13",
            },
            "2027-04-15 10:45",
        )
        self.assertEqual(self.sql("SELECT completed_at FROM fire_watches"), [("",)])

        self.post_ok(
            detail,
            {
                "form": "complete",
                "completed_at": "2027-04-15 10:45",
                "completed_by": "Omar1050S13",
            },
        )
        self.assertEqual(
            self.sql("SELECT completed_at FROM fire_watches"),
            [("2027-04-15 10:45",)],
        )

        self.post_refused(
            detail,
            {
                "form": "correct_check",
                "check_id": str(check_a),
                "checked_at": "2027-04-15 10:50",
                "checked_by": "Mona1050S13",
                "result": "clear",
                "note": "",
                **reason,
            },
            "2027-04-15 10:45",
        )
        self.assertEqual(
            self.sql("SELECT checked_at FROM fire_watch_checks WHERE id=?", (check_a,)),
            [("2027-04-15 10:45",)],
        )

        self.post_refused(
            detail,
            {"form": "restore_check", "check_id": str(check_b), **reason},
            "2027-04-15 10:45",
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM fire_watch_checks WHERE id=?", (check_b,)),
            [(1,)],
        )
        body = self.get_ok(detail)
        self.assertIn("standing checks: 1", body)
