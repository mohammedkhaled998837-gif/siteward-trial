"""Timed checks recorded during a hot-work fire watch.

The watch period itself is the manager-entered minutes on the
log (1926.352 sets no number); checks are the watcher's own
recorded rounds inside that period.  Each check states its
result explicitly — clear or smoke_or_fire, nothing preselected
— and an alarm needs a note saying what was seen.  Sign-off is
refused while the latest standing check is an alarm, so a watch
never closes over unresolved smoke or fire.
"""

import csv
import io
from typing import TYPE_CHECKING, cast

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .fire_watch_actions import _moment

_RESULTS = ("clear", "smoke_or_fire")


class FireWatchChecksMixin(PageMixin):
    if TYPE_CHECKING:

        def _fire_watch(self, conn: Connection, pk: str) -> Row | None:
            raise NotImplementedError

        def _fw_refusal(self, watch: Row, errors: list[str]) -> Response:
            raise NotImplementedError

        def _reason_errors(self, f: Fields) -> list[str]:
            raise NotImplementedError

    def _fw_checks(self, conn: Connection, watch: Row) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT * FROM fire_watch_checks WHERE fire_watch_id=? "
                "ORDER BY checked_at, id",
                (watch["id"],),
            ).fetchall(),
        )

    def _fw_checks_section(self, conn: Connection, watch: Row) -> str:
        checks = self._fw_checks(conn, watch)
        standing = [c for c in checks if not c["withdrawn"]]
        clear = sum(1 for c in standing if c["result"] == "clear")
        alarm = sum(1 for c in standing if c["result"] == "smoke_or_fire")
        last = standing[-1] if standing else None
        ended = _moment(watch["work_ended_at"])
        last_text = "no standing check yet"
        if last is not None:
            last_text = f"last check {last['checked_at']} by {last['checked_by']}"
            at = _moment(last["checked_at"])
            if ended is not None and at is not None:
                minutes = int((at - ended).total_seconds() // 60)
                last_text += f", {minutes} minutes after work ended"
        body = (
            "<h2>Watch checks</h2>"
            f"<p>standing checks: {len(standing)} · clear: {clear} · "
            f"smoke or fire: {alarm} · {esc(last_text)}. "
            f"<a href='/fire-watch/{watch['id']}/checks.csv'>"
            "Download checks CSV</a></p>"
        )
        if checks:
            body += (
                "<table><tr><th>Checked at</th><th>By</th><th>Result</th>"
                "<th>Note</th><th>Status</th></tr>"
            )
            for c in checks:
                status = "withdrawn" if c["withdrawn"] else "standing"
                if c["withdrawn"]:
                    status += f" ({c['withdraw_reason']})"
                body += (
                    f"<tr><td>{esc(c['checked_at'])}</td>"
                    f"<td>{esc(c['checked_by'])}</td>"
                    f"<td>{esc(c['result'])}</td>"
                    f"<td>{esc(c['note'])}</td>"
                    f"<td>{esc(status)}"
                    + (
                        f"<br>{esc(c['correction_note'])}"
                        if c["correction_note"]
                        else ""
                    )
                    + "</td></tr>"
                )
            body += "</table>"
        if not watch["withdrawn"] and not watch["completed_at"]:
            body += (
                "<form method='post' class='card'>"
                "<h2>Record a watch check</h2>"
                "<input type='hidden' name='form' value='record_check'>"
                "<label>Checked at (YYYY-MM-DD HH:MM)</label>"
                "<input name='checked_at'>"
                "<label>Checked by</label><input name='checked_by'>"
                "<label>Result (clear or smoke_or_fire)</label>"
                "<input name='result'>"
                "<label>Note (required for smoke_or_fire)</label>"
                "<input name='note'>"
                "<button>Record check</button></form>"
            )
        for c in checks:
            form = "restore_check" if c["withdrawn"] else "withdraw_check"
            title = "Restore" if c["withdrawn"] else "Withdraw"
            body += (
                "<form method='post' class='card'>"
                f"<h2>{title} check {esc(c['checked_at'])}</h2>"
                f"<input type='hidden' name='form' value='{form}'>"
                f"<input type='hidden' name='check_id' value='{c['id']}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                f"<button>{title} check</button></form>"
            )
            if not c["withdrawn"]:
                body += (
                    "<form method='post' class='card'>"
                    f"<h2>Correct check {esc(c['checked_at'])}</h2>"
                    "<input type='hidden' name='form' value='correct_check'>"
                    f"<input type='hidden' name='check_id' value='{c['id']}'>"
                    "<label>Checked at (YYYY-MM-DD HH:MM)</label>"
                    f"<input name='checked_at' value='{esc(c['checked_at'])}'>"
                    "<label>Checked by</label>"
                    f"<input name='checked_by' value='{esc(c['checked_by'])}'>"
                    "<label>Result (clear or smoke_or_fire)</label>"
                    f"<input name='result' value='{esc(c['result'])}'>"
                    "<label>Note</label>"
                    f"<input name='note' value='{esc(c['note'])}'>"
                    "<label>Reason</label><input name='reason'>"
                    "<label>Actor</label><input name='actor'>"
                    "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                    "<button>Correct check</button></form>"
                )
        return body

    def _fw_check_errors(
        self,
        conn: Connection,
        watch: Row,
        f: Fields,
        exclude_id: object = None,
    ) -> tuple[list[str], str, str, str, str]:
        at_text = f.get("checked_at", "").strip()
        by = f.get("checked_by", "").strip()
        result = f.get("result", "").strip()
        note = f.get("note", "").strip()
        errors: list[str] = []
        at = _moment(at_text) if at_text else None
        if not at_text:
            errors.append(
                "checked_at is empty; enter it — it is never filled in for you."
            )
        elif at is None:
            errors.append(
                f"checked_at '{at_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        ended = _moment(watch["work_ended_at"])
        if at is not None and ended is not None and at < ended:
            errors.append(
                f"checked_at {at_text} is before work ended "
                f"{watch['work_ended_at']}; a watch check belongs to "
                "the period after hot work, so nothing was saved."
            )
        if not by:
            errors.append(
                "checked_by is empty; enter it — it is never filled in for you."
            )
        if not result:
            errors.append(
                "result is empty; state clear or smoke_or_fire — "
                "it is never chosen for you."
            )
        elif result not in _RESULTS:
            errors.append(
                f"result '{result}' is not clear or smoke_or_fire; "
                "state what the check found."
            )
        if result == "smoke_or_fire" and not note:
            errors.append(
                "note is empty; an alarm check says what was seen "
                "and where, so nothing was saved."
            )
        if at is not None and by:
            dup = conn.execute(
                "SELECT id FROM fire_watch_checks WHERE fire_watch_id=? "
                "AND checked_at=? AND lower(checked_by)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (watch["id"], at_text, by, exclude_id or -1),
            ).fetchone()
            if dup is not None:
                errors.append(
                    f"A check at {at_text} by {by} is already recorded "
                    "for this watch; correct that check instead of "
                    "counting the round twice."
                )
        return errors, at_text, by, result, note

    def _fw_record_check(self, conn: Connection, watch: Row, f: Fields) -> Response:
        if watch["completed_at"]:
            return self._fw_refusal(
                watch,
                [
                    (
                        f"Fire watch for {watch['permit_id']} is signed off "
                        f"at {watch['completed_at']}; no check is recorded "
                        "after sign-off."
                    )
                ],
            )
        errors, at_text, by, result, note = self._fw_check_errors(conn, watch, f)
        if errors:
            return self._fw_refusal(watch, errors)
        conn.execute(
            "INSERT INTO fire_watch_checks(fire_watch_id, checked_at, "
            "checked_by, result, note) VALUES(?,?,?,?,?)",
            (watch["id"], at_text, by, result, note),
        )
        return self.redirect(f"/fire-watch/{watch['id']}")

    def _fw_check_row(self, conn: Connection, watch: Row, f: Fields) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT * FROM fire_watch_checks WHERE id=? AND fire_watch_id=?",
                (f.get("check_id", "").strip(), watch["id"]),
            ).fetchone(),
        )

    def _fw_withdraw_check(
        self, conn: Connection, watch: Row, f: Fields, restore: bool
    ) -> Response:
        check = self._fw_check_row(conn, watch, f)
        errors = self._reason_errors(f)
        if check is None:
            errors.append("That check is not on this fire watch.")
        elif restore and not check["withdrawn"]:
            errors.append(f"Check {check['checked_at']} is not withdrawn.")
        elif not restore and check["withdrawn"]:
            errors.append(f"Check {check['checked_at']} is already withdrawn.")
        if restore and check is not None:
            dup = conn.execute(
                "SELECT id FROM fire_watch_checks WHERE fire_watch_id=? "
                "AND checked_at=? AND lower(checked_by)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (
                    watch["id"],
                    check["checked_at"],
                    check["checked_by"],
                    check["id"],
                ),
            ).fetchone()
            if dup is not None:
                errors.append(
                    "Restoring this check would count the same round "
                    "twice; withdraw the standing one first."
                )
        if errors:
            return self._fw_refusal(watch, errors)
        assert check is not None
        if restore:
            conn.execute(
                "UPDATE fire_watch_checks SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (check["id"],),
            )
        else:
            conn.execute(
                "UPDATE fire_watch_checks SET withdrawn=1, "
                "withdraw_reason=? WHERE id=?",
                (
                    (
                        f"{f['reason'].strip()} ({f['actor'].strip()}, "
                        f"{f['event_date'].strip()})"
                    ),
                    check["id"],
                ),
            )
        return self.redirect(f"/fire-watch/{watch['id']}")

    def _fw_correct_check(self, conn: Connection, watch: Row, f: Fields) -> Response:
        check = self._fw_check_row(conn, watch, f)
        errors = self._reason_errors(f)
        if check is None:
            errors.append("That check is not on this fire watch.")
            return self._fw_refusal(watch, errors)
        if check["withdrawn"]:
            errors.append(
                f"Check {check['checked_at']} is withdrawn; restore "
                "it before correcting it."
            )
        more, at_text, by, result, note = self._fw_check_errors(
            conn, watch, f, exclude_id=check["id"]
        )
        errors += more
        if errors:
            return self._fw_refusal(watch, errors)
        changes = []
        for label, old, new in (
            ("checked_at", check["checked_at"], at_text),
            ("checked_by", check["checked_by"], by),
            ("result", check["result"], result),
            ("note", check["note"], note),
        ):
            if old != new:
                changes.append(f"{label} {old} -> {new}")
        note_text = (
            f"Corrected {f['event_date'].strip()} by {f['actor'].strip()}: "
            + ("; ".join(changes) if changes else "no field changed")
            + f" — {f['reason'].strip()}"
        )
        prior = check["correction_note"]
        conn.execute(
            "UPDATE fire_watch_checks SET checked_at=?, checked_by=?, "
            "result=?, note=?, correction_note=? WHERE id=?",
            (
                at_text,
                by,
                result,
                note,
                (prior + " " + note_text).strip(),
                check["id"],
            ),
        )
        return self.redirect(f"/fire-watch/{watch['id']}")

    def fire_watch_checks_csv(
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
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "permit_id",
                "checked_at",
                "checked_by",
                "result",
                "note",
                "status",
            ]
        )
        for c in self._fw_checks(conn, watch):
            writer.writerow(
                [
                    csv_cell(watch["permit_id"]),
                    c["checked_at"],
                    csv_cell(c["checked_by"]),
                    c["result"],
                    csv_cell(c["note"]),
                    "withdrawn" if c["withdrawn"] else "standing",
                ]
            )
        return self.download("fire-watch-checks.csv", buf.getvalue())
