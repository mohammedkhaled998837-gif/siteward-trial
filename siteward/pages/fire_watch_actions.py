"""Fire watch detail actions: sign-off, correction, withdraw /
restore and CSV export.  Split from fire_watch.py by job;
FireWatchMixin inherits this.
"""

import csv
import io
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from .common import MOMENT_FMT, Connection, Fields, Files, Response, Row, esc, moment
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


class FireWatchActionsMixin(ReasonErrorsMixin):
    # FireWatchMixin provides these; declared for the type checker.
    def _fire_watch(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _fire_watch_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    if TYPE_CHECKING:

        def _fw_checks_section(self, conn: Connection, watch: Row) -> str:
            raise NotImplementedError

        def _fw_record_check(self, conn: Connection, watch: Row, f: Fields) -> Response:
            raise NotImplementedError

        def _fw_withdraw_check(
            self, conn: Connection, watch: Row, f: Fields, restore: bool
        ) -> Response:
            raise NotImplementedError

        def _fw_correct_check(
            self, conn: Connection, watch: Row, f: Fields
        ) -> Response:
            raise NotImplementedError

    def fire_watch_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        watch = self._fire_watch(conn, pk)
        if watch is None:
            return self.html("Fire watch", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._fire_watch_action(conn, watch, f)
        body = (
            f"<h1>Fire watch — {esc(watch['permit_id'])}</h1>"
            f"<p>Site: {esc(watch['site'])} · {esc(watch['location'])}<br>"
            f"Watcher: {esc(watch['watcher'])}<br>"
            f"Work ended: {esc(watch['work_ended_at'])} · watch "
            f"{esc(watch['watch_minutes'])} minutes · watch until "
            f"{_until_text(watch) or '—'}<br>"
            f"Status: <b>{_status(watch)}</b>"
            + (
                f" at {esc(watch['completed_at'])} by {esc(watch['completed_by'])}"
                if watch["completed_at"]
                else ""
            )
            + (f" ({esc(watch['withdraw_reason'])})" if watch["withdrawn"] else "")
            + "</p>"
            + (
                f"<p>{esc(watch['correction_note'])}</p>"
                if watch["correction_note"]
                else ""
            )
            + "<p><a href='/fire-watch'>All fire watches</a> · "
            "<a href='/permits'>Permits</a></p>"
        )
        if watch["withdrawn"]:
            body += self._fw_form("restore", "Restore fire watch")
        elif not watch["completed_at"]:
            body += (
                "<form method='post' class='card'><h2>Sign off watch</h2>"
                "<input type='hidden' name='form' value='complete'>"
                "<label>Completed at (YYYY-MM-DD HH:MM)</label>"
                "<input name='completed_at'>"
                "<label>Completed by</label><input name='completed_by'>"
                "<button>Sign off</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct watcher / work end / minutes</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Watcher</label>"
                f"<input name='watcher' value='{esc(watch['watcher'])}'>"
                "<label>Work ended at (YYYY-MM-DD HH:MM)</label>"
                f"<input name='work_ended_at' "
                f"value='{esc(watch['work_ended_at'])}'>"
                "<label>Watch minutes (manager-entered)</label>"
                f"<input name='watch_minutes' "
                f"value='{esc(watch['watch_minutes'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                + self._fw_form("withdraw", "Withdraw fire watch")
            )
        else:
            body += self._fw_form("withdraw", "Withdraw fire watch")
        body += self._fw_checks_section(conn, watch)
        return self.html(f"Fire watch {watch['permit_id']}", body)

    @staticmethod
    def _fw_form(form: str, title: str) -> str:
        inputs = "".join(
            f"<label>{label}</label><input name='{name}'>"
            for name, label in (
                ("reason", "Reason"),
                ("actor", "Actor"),
                ("event_date", "Date (YYYY-MM-DD)"),
            )
        )
        return (
            "<form method='post' class='card'>"
            f"<h2>{title}</h2>"
            f"<input type='hidden' name='form' value='{form}'>"
            + inputs
            + f"<button>{title}</button></form>"
        )

    def _fw_refusal(self, watch: Row, errors: list[str]) -> Response:
        return self.html(
            "Fire watch",
            self.errors_block(errors)
            + f"<p><a href='/fire-watch/{watch['id']}'>Back to fire watch</a></p>",
        )

    def _fire_watch_action(self, conn: Connection, watch: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form == "restore":
            return self._fw_restore(conn, watch, f)
        if watch["withdrawn"]:
            return self._fw_refusal(
                watch,
                [
                    (
                        f"Fire watch for {watch['permit_id']} is withdrawn "
                        f"({watch['withdraw_reason']}); restore it before "
                        "signing off or correcting it."
                    )
                ],
            )
        if form == "record_check":
            return self._fw_record_check(conn, watch, f)
        if form == "withdraw_check":
            return self._fw_withdraw_check(conn, watch, f, restore=False)
        if form == "restore_check":
            return self._fw_withdraw_check(conn, watch, f, restore=True)
        if form == "correct_check":
            return self._fw_correct_check(conn, watch, f)
        if form == "complete":
            return self._fw_complete(conn, watch, f)
        if form == "correct":
            return self._fw_correct(conn, watch, f)
        if form == "withdraw":
            return self._fw_withdraw(conn, watch, f)
        return self._fw_refusal(watch, [f"Unknown form '{form}'."])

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
        ended_text = f.get("work_ended_at", "").strip()
        minutes_text = f.get("watch_minutes", "").strip()
        errors = self._reason_errors(f)
        if watch["completed_at"]:
            errors.append(
                f"Fire watch for {watch['permit_id']} is signed off; "
                "a completed watch is not corrected — withdraw it "
                "with a reason if it was logged in error."
            )
        if not watcher:
            errors.append("watcher is empty; enter it — it is never filled in for you.")
        if not ended_text:
            errors.append(
                "work_ended_at is empty; enter it — it is never filled in for you."
            )
        elif _moment(ended_text) is None:
            errors.append(
                f"work_ended_at '{ended_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        minutes = self._fw_minutes(minutes_text, errors)
        if errors:
            return self._fw_refusal(watch, errors)
        changes = []
        if watcher != watch["watcher"]:
            changes.append(f"watcher {watch['watcher']} -> {watcher}")
        if ended_text != watch["work_ended_at"]:
            changes.append(f"work_ended_at {watch['work_ended_at']} -> {ended_text}")
        if minutes != int(watch["watch_minutes"]):
            changes.append(f"watch_minutes {watch['watch_minutes']} -> {minutes}")
        note = (
            f"Corrected {f['event_date'].strip()} by {f['actor'].strip()}: "
            + ("; ".join(changes) if changes else "no field changed")
            + f" — {f['reason'].strip()}"
        )
        prior = watch["correction_note"]
        conn.execute(
            "UPDATE fire_watches SET watcher=?, work_ended_at=?, "
            "watch_minutes=?, correction_note=? WHERE id=?",
            (
                watcher,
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
        conn.execute(
            "UPDATE fire_watches SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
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
        if standing is not None:
            errors.append(
                f"Permit {watch['permit_id']} already has a standing "
                "fire watch; restoring this one would count the watch "
                "twice, so withdraw the other first."
            )
        if errors:
            return self._fw_refusal(watch, errors)
        conn.execute(
            "UPDATE fire_watches SET withdrawn=0, withdraw_reason='' WHERE id=?",
            (watch["id"],),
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
                ]
            )
        return self.download("fire-watch.csv", buf.getvalue())
