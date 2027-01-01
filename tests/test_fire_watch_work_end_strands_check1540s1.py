"""Fire-watch work-end correction must not strand a standing check.

Hand calculation first (today 2027-04-15, site opened 2026-12-01):
- Work ended 10:00, watch 60 minutes, so watch until 11:00.
  A clear check at 10:30 stands 30 minutes after work ended.
- Correcting work_ended_at 10:00 -> 11:00 would leave that
  standing check 30 minutes before work ended, the state the
  check door refuses at recording: refused naming the check at
  10:30 and the new work end 11:00; stored end stays 10:00.
- Correcting work_ended_at 10:00 -> 10:30 exactly stands: the
  check is at the moment work ended, watch until 11:30.
- Withdrawing the 10:30 check first, correcting the end to
  11:00 stands (watch until 12:00); restoring the check then
  is refused naming work ended 11:00, check stays withdrawn.
"""

from tests.test_fire_watch2982 import FireWatch2982Tests


class FireWatchWorkEndStrandsCheck1540s1Tests(FireWatch2982Tests):
    def test_work_end_correction_and_check_restore(self) -> None:
        self.post_ok(
            "/companies",
            {
                "name": "OWN2982",
                "kind": "own",
                "contact": "c1540s1",
                "scope": "site work",
            },
        )
        self.issue("HW1-1540S1", "hot_work", "2027-04-15T10:00")
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW1-1540S1",
                "watcher": "Mona1540S1",
                "work_ended_at": "2027-04-15 10:00",
                "watch_minutes": "60",
            },
        )
        fw = self.sql("SELECT id FROM fire_watches")[0][0]
        detail = f"/fire-watch/{fw}"
        self.post_ok(
            detail,
            {
                "form": "record_check",
                "checked_at": "2027-04-15 10:30",
                "checked_by": "Mona1540S1",
                "result": "clear",
                "note": "",
            },
        )

        def correct(end: str) -> dict[str, str]:
            return {
                "form": "correct",
                "watcher": "Mona1540S1",
                "work_ended_at": end,
                "watch_minutes": "60",
                "reason": "end time put straight1540s1",
                "actor": "Layla1540S1",
                "event_date": "2027-04-15",
            }

        # 10:30 check would stand 30 minutes before an 11:00 end.
        self.post_refused(detail, correct("2027-04-15 11:00"), "2027-04-15 10:30")
        self.assertEqual(
            self.sql("SELECT work_ended_at FROM fire_watches"),
            [("2027-04-15 10:00",)],
        )

        # Exactly at the check stands; watch until 11:30.
        self.post_ok(detail, correct("2027-04-15 10:30"))
        self.assertEqual(
            self.sql("SELECT work_ended_at FROM fire_watches"),
            [("2027-04-15 10:30",)],
        )
        self.assertIn("2027-04-15 11:30", self.get_ok(detail))

        # Withdraw the check, then the 11:00 end stands.
        check_id = self.sql("SELECT id FROM fire_watch_checks")[0][0]
        reason = {
            "check_id": str(check_id),
            "reason": "round logged twice1540s1",
            "actor": "Layla1540S1",
            "event_date": "2027-04-15",
        }
        self.post_ok(detail, {"form": "withdraw_check", **reason})
        self.post_ok(detail, correct("2027-04-15 11:00"))
        self.assertEqual(
            self.sql("SELECT work_ended_at FROM fire_watches"),
            [("2027-04-15 11:00",)],
        )

        # Restoring it would stand it before work ended.
        self.post_refused(
            detail, {"form": "restore_check", **reason}, "before work ended"
        )
        self.assertEqual(self.sql("SELECT withdrawn FROM fire_watch_checks"), [(1,)])
