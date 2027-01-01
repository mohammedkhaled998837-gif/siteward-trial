"""
Fire watch completion, correction, withdraw/restore and CSV export. Split from
fire_watch_actions.py by job; FireWatchActionsMixin inherits this and re-exports
the helpers.
"""

import csv
import io
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from .common import (
    MOMENT_FMT,
    Connection,
    Fields,
    Files,
    Response,
    Row,
    moment,
)
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

_FMT = MOMENT_FMT
_moment = moment


def _until(watch: Row) -> datetime | None:
    ended = _moment(watch["work_ended_at"])
    if ended is None:
        return None
    try:
        return ended + timedelta(minutes=int(watch["watch_minutes"]))
    except OverflowError:
        return None


def _until_text(watch: Row) -> str:
    until = _until(watch)
    if until is not None:
        return until.strftime(_FMT)
    if _moment(watch["work_ended_at"]) is not None:
        # Work ended plus the entered minutes lands past the last
        # enterable moment; name it instead of failing.
        return "after 9999-12-31 23:59"
    return ""


def _status(watch: Row) -> str:
    if watch["withdrawn"]:
        return "withdrawn"
    return "completed" if watch["completed_at"] else "watching"


class FireWatchFinishMixin(ReasonErrorsMixin):
    if TYPE_CHECKING:

        def _fw_site_life_error(
            self,
            conn: Connection,
            site_name: str,
            ended_text: str,
            what: str = "fire watch",
        ) -> str: ...
        def _fw_refusal(self, watch: Row, errors: list[str]) -> Response: ...
        def _fw_before_permit_error(
            self, conn: Connection, permit_pk: object, permit_id: str, ended_text: str
        ) -> str: ...
        def _fw_two_sites_error(
            self,
            conn: Connection,
            watcher: str,
            site_name: str,
            ended_text: str,
            minutes: int,
            exclude_id: object = 0,
        ) -> str: ...
        def _fire_watch_rows(self, conn: Connection) -> list[Row]: ...

    def _fw_complete(self, conn: Connection, watch: Row, f: Fields) -> Response:
        at_text = f.get("completed_at", "").strip()
        by = f.get("completed_by", "").strip()
        errors: list[str] = []
        if watch["completed_at"]:
            errors.append(
                f"Fire watch for {watch['permit_id']} was already "
                f"signed off at {watch['completed_at']} by "
                f"{watch['completed_by']}."
            )
        at = _moment(at_text) if at_text else None
        if not at_text:
            errors.append(
                "completed_at is empty; enter it — it is never filled in for you."
            )
        elif at is None:
            errors.append(
                f"completed_at '{at_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        else:
            future = self.future_event_date_error(at_text[:10], "completed_at")
            if future:
                errors.append(future)
            # Signing off is a happened moment at the permit's
            # site, like work ending: a sign-off dated after the
            # site closed (or before it opened) is refused naming
            # the site and its closure or opening date; signing
            # off on the closure day itself stands.
            life = self._fw_site_life_error(
                conn, watch["site"], at_text, "fire watch sign-off"
            )
            if life:
                errors.append(life)
        until = _until(watch)
        if at is not None and until is None and _until_text(watch):
            errors.append(
                f"completed_at {at_text} is before the fire watch "
                f"ends {_until_text(watch)} ({watch['watch_minutes']} "
                f"minutes after work ended {watch['work_ended_at']}); "
                "the watch is not complete yet, so nothing was saved."
            )
        if at is not None and until is not None and at < until:
            errors.append(
                f"completed_at {at_text} is before the fire watch "
                f"ends {until.strftime(_FMT)} ({watch['watch_minutes']} "
                f"minutes after work ended {watch['work_ended_at']}); "
                "the watch is not complete yet, so nothing was saved."
            )
        if not by:
            errors.append(
                "completed_by is empty; enter it — it is never filled in for you."
            )
        latest = conn.execute(
            "SELECT checked_at, result FROM fire_watch_checks "
            "WHERE fire_watch_id=? AND withdrawn=0 "
            "ORDER BY checked_at DESC, id DESC LIMIT 1",
            (watch["id"],),
        ).fetchone()
        if (
            latest is not None
            and at is not None
            and (_moment(str(latest["checked_at"])) or at) > at
        ):
            # A check after sign-off is refused at recording, so
            # signing off before a standing check already recorded
            # is refused too: the watch never reads completed
            # before its latest round. Exactly at that round stands.
            errors.append(
                f"completed_at {at_text} is before the latest "
                f"standing check at {latest['checked_at']}; sign "
                "the watch off at or after that check, so nothing "
                "was saved."
            )
        if latest is not None and latest["result"] == "smoke_or_fire":
            errors.append(
                f"The latest standing check at {latest['checked_at']} "
                "found smoke or fire; record a later clear check (or "
                "withdraw that check with a reason) before signing "
                "the watch off, so nothing was saved."
            )
        if errors:
            return self._fw_refusal(watch, errors)
        conn.execute(
            "UPDATE fire_watches SET completed_at=?, completed_by=? WHERE id=?",
            (at_text, by, watch["id"]),
        )
        return self.redirect(f"/fire-watch/{watch['id']}")

    def _fw_correct(self, conn: Connection, watch: Row, f: Fields) -> Response:
        watcher = f.get("watcher", "").strip()
        completed_by = f.get("completed_by", watch["completed_by"]).strip()
        ended_text = f.get("work_ended_at", "").strip()
        minutes_text = f.get("watch_minutes", "").strip()
        errors = self._reason_errors(f)
        if watch["completed_at"] and (
            ended_text != watch["work_ended_at"]
            or minutes_text != str(watch["watch_minutes"])
        ):
            errors.append(
                f"Fire watch for {watch['permit_id']} is signed off; "
                "only watcher and signer spelling can be corrected — "
                "work end and watch minutes stand as signed off."
            )
        if not watcher:
            errors.append("watcher is empty; enter it — it is never filled in for you.")
        if watch["completed_at"] and not completed_by:
            errors.append(
                "completed_by is empty; enter it — it is never filled in for you."
            )
        if not ended_text:
            errors.append(
                "work_ended_at is empty; enter it — it is never filled in for you."
            )
        elif _moment(ended_text) is None:
            errors.append(
                f"work_ended_at '{ended_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        else:
            future = self.future_event_date_error(ended_text[:10], "work_ended_at")
            if future:
                errors.append(future)
            life = self._fw_site_life_error(conn, watch["site"], ended_text)
            if life:
                errors.append(life)
            before = self._fw_before_permit_error(
                conn, watch["permit_pk"], str(watch["permit_id"]), ended_text
            )
            if before:
                errors.append(before)
            if ended_text != watch["work_ended_at"]:
                # A check before work ended is refused at
                # recording, so moving the work end later must
                # not strand a standing check before it: that
                # round was not a watch check. Withdraw or
                # correct that check first; a check exactly at
                # the new work end stands.
                stranded = conn.execute(
                    "SELECT checked_at FROM fire_watch_checks "
                    "WHERE fire_watch_id=? AND withdrawn=0 "
                    "AND checked_at<? ORDER BY checked_at, id LIMIT 1",
                    (watch["id"], ended_text),
                ).fetchone()
                if stranded is not None:
                    errors.append(
                        f"work_ended_at {ended_text} would leave the "
                        f"standing check at {stranded['checked_at']} "
                        "before work ended; a watch check belongs to "
                        "the period after hot work, so withdraw or "
                        "correct that check first — nothing was saved."
                    )
        minutes = self._fw_minutes(minutes_text, errors)
        two_sites = self._fw_two_sites_error(
            conn, watcher, str(watch["site"]), ended_text, minutes, watch["id"]
        )
        if two_sites:
            errors.append(two_sites)
        if errors:
            return self._fw_refusal(watch, errors)
        changes = []
        if watcher != watch["watcher"]:
            changes.append(f"watcher {watch['watcher']} -> {watcher}")
        if watch["completed_at"] and completed_by != watch["completed_by"]:
            changes.append(f"completed_by {watch['completed_by']} -> {completed_by}")
        if ended_text != watch["work_ended_at"]:
            changes.append(f"work_ended_at {watch['work_ended_at']} -> {ended_text}")
        if minutes != int(watch["watch_minutes"]):
            changes.append(f"watch_minutes {watch['watch_minutes']} -> {minutes}")
        if not changes:
            return self._fw_refusal(
                watch,
                [
                    (
                        f"Fire watch for {watch['permit_id']} already stands "
                        f"with watcher {watcher}, work ended {ended_text} "
                        f"and {minutes} watch minutes; a correction that "
                        "changes nothing is not recorded, so nothing was "
                        "stored."
                    )
                ],
            )
        note = (
            f"Corrected {f['event_date'].strip()} by {f['actor'].strip()}: "
            + "; ".join(changes)
            + f" — {f['reason'].strip()}"
        )
        prior = watch["correction_note"]
        conn.execute(
            "UPDATE fire_watches SET watcher=?, completed_by=?, "
            "work_ended_at=?, watch_minutes=?, correction_note=? WHERE id=?",
            (
                watcher,
                completed_by if watch["completed_at"] else watch["completed_by"],
                ended_text,
                minutes,
                (prior + " " + note).strip(),
                watch["id"],
            ),
        )
        return self.redirect(f"/fire-watch/{watch['id']}")

    @staticmethod
    def _fw_minutes(text: str, errors: list[str]) -> int:
        if not text:
            errors.append(
                "watch_minutes is empty; the manager enters the watch "
                "period — it is never filled in for you."
            )
            return 0
        if not text.isascii() or not text.isdigit():
            errors.append(
                f"watch_minutes '{text}' is not a positive whole number "
                "of minutes; enter the manager's watch period."
            )
            return 0
        if len(text.lstrip("0")) > 7:
            errors.append(
                f"watch_minutes '{text}' is implausibly large; check "
                "the manager-entered watch period."
            )
            return 0
        if int(text) <= 0:
            errors.append(
                f"watch_minutes '{text}' is not a positive whole number "
                "of minutes; enter the manager's watch period."
            )
            return 0
        return int(text)

    def _fw_withdraw(self, conn: Connection, watch: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._fw_refusal(watch, errors)
        note = (
            f"Withdrawn {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}."
        )
        conn.execute(
            "UPDATE fire_watches SET withdrawn=1, withdraw_reason=?, "
            "correction_note=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                ((watch["correction_note"] or "") + " " + note).strip(),
                watch["id"],
            ),
        )
        return self.redirect(f"/fire-watch/{watch['id']}")

    def _fw_restore(self, conn: Connection, watch: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not watch["withdrawn"]:
            errors.append(f"Fire watch for {watch['permit_id']} is not withdrawn.")
        standing = conn.execute(
            "SELECT id FROM fire_watches WHERE permit_pk=? AND withdrawn=0 AND id<>?",
            (watch["permit_pk"], watch["id"]),
        ).fetchone()
        life = self._fw_site_life_error(conn, watch["site"], watch["work_ended_at"])
        if life:
            errors.append(life)
        # A signed-off watch brings its sign-off moment back live
        # too: restoring it after the site closed before that
        # moment would stand a sign-off outside the site's life,
        # the state signing off itself refuses. Reopen the site
        # with a reason first if the closure date is wrong.
        if watch["completed_at"]:
            signoff_life = self._fw_site_life_error(
                conn, watch["site"], watch["completed_at"], "fire watch sign-off"
            )
            if signoff_life:
                errors.append(signoff_life)
        # Standing checks come back live with the watch too, so
        # each is rechecked against the site's life like recording
        # or restoring that check itself: a check dated after the
        # site closed (the watch withdrawn before closure, so
        # closure was not blocked) stays withdrawn with its watch.
        for check in conn.execute(
            "SELECT checked_at FROM fire_watch_checks "
            "WHERE fire_watch_id=? AND withdrawn=0 ORDER BY checked_at, id",
            (watch["id"],),
        ).fetchall():
            check_life = self._fw_site_life_error(
                conn, watch["site"], str(check["checked_at"]), "fire watch check"
            )
            if check_life:
                errors.append(
                    f"Restoring this watch would revive its standing "
                    f"check at {check['checked_at']}: {check_life}"
                )
        two_sites = self._fw_two_sites_error(
            conn,
            str(watch["watcher"]),
            str(watch["site"]),
            str(watch["work_ended_at"]),
            int(watch["watch_minutes"]),
            watch["id"],
        )
        if two_sites:
            errors.append(two_sites)
        if standing is not None:
            errors.append(
                f"Permit {watch['permit_id']} already has a standing "
                "fire watch; restoring this one would count the watch "
                "twice, so withdraw the other first."
            )
        if errors:
            return self._fw_refusal(watch, errors)
        note = (
            f"Restored {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}."
        )
        conn.execute(
            "UPDATE fire_watches SET withdrawn=0, withdraw_reason='', "
            "correction_note=? WHERE id=?",
            (
                ((watch["correction_note"] or "") + " " + note).strip(),
                watch["id"],
            ),
        )
        return self.redirect(f"/fire-watch/{watch['id']}")

    def fire_watch_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "permit_id",
                "site",
                "location",
                "watcher",
                "work_ended_at",
                "watch_minutes",
                "watch_until",
                "status",
                "completed_at",
                "completed_by",
                "correction_note",
            ]
        )
        for watch in self._fire_watch_rows(conn):
            writer.writerow(
                [
                    csv_cell(watch["permit_id"]),
                    csv_cell(watch["site"]),
                    csv_cell(watch["location"]),
                    csv_cell(watch["watcher"]),
                    watch["work_ended_at"],
                    watch["watch_minutes"],
                    _until_text(watch),
                    _status(watch),
                    watch["completed_at"],
                    csv_cell(watch["completed_by"]),
                    csv_cell(watch["correction_note"] or ""),
                ]
            )
        return self.download("fire-watch.csv", buf.getvalue())
