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

from ..importing_common import identity_key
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

        def _fw_site_life_error(
            self,
            conn: Connection,
            site_name: str,
            ended_text: str,
            what: str = "fire watch",
        ) -> str:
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

    def _fw_standing_check(
        self,
        conn: Connection,
        watch: Row,
        at_text: str,
        by: str,
        exclude_id: object = None,
    ) -> Row | None:
        """The standing check for this moment and checker, if any.

        The checker is compared by identity, so respelling the
        name (case, extra spaces) is the same round, not a second
        one; a withdrawn check does not block.
        """
        wanted = identity_key(by)
        for row in self._fw_checks(conn, watch):
            if (
                not row["withdrawn"]
                and row["checked_at"] == at_text
                and identity_key(str(row["checked_by"])) == wanted
                and row["id"] != (exclude_id or -1)
            ):
                return row
        return None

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
        else:
            future = self.future_event_date_error(at_text[:10], "checked_at")
            if future:
                errors.append(future)
            # A timed check is a happened moment at the permit's
            # site, like work ending and signing off: a check
            # dated after the site closed (or before it opened)
            # is refused naming the site and its closure or
            # opening date; a check on the closure day stands.
            life = self._fw_site_life_error(
                conn, watch["site"], at_text, "fire watch check"
            )
            if life:
                errors.append(life)
        signed_off = _moment(watch["completed_at"]) if watch["completed_at"] else None
        if at is not None and signed_off is not None and at > signed_off:
            # Recording a check after sign-off is refused, so
            # correcting one to after the sign-off moment is too;
            # exactly at sign-off stands.
            errors.append(
                f"checked_at {at_text} is after the watch was "
                f"signed off at {watch['completed_at']}; a check "
                "after sign-off is not recorded, so nothing was "
                "saved."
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
            dup = self._fw_standing_check(conn, watch, at_text, by, exclude_id)
            if dup is not None:
                errors.append(
                    f"A check at {at_text} by {dup['checked_by']} is "
                    "already recorded for this watch; correct that "
                    "check instead of counting the round twice."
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
        if restore and check is not None and watch["completed_at"]:
            checked = _moment(str(check["checked_at"]))
            signed_off = _moment(str(watch["completed_at"]))
            if checked is not None and signed_off is not None and checked > signed_off:
                errors.append(
                    f"Restoring this check at {check['checked_at']} "
                    "would stand a check after the watch was signed "
                    f"off at {watch['completed_at']}; a check after "
                    "sign-off is not recorded, so it stays withdrawn."
                )
        if restore and check is not None and check["withdrawn"]:
            if str(check["checked_at"]) < str(watch["work_ended_at"]):
                # The work end may have been corrected later
                # while this check stood withdrawn; restoring
                # would stand a check before work ended, the
                # record recording refuses.
                errors.append(
                    f"Restoring this check at {check['checked_at']} "
                    "would stand it before work ended "
                    f"{watch['work_ended_at']}; a watch check "
                    "belongs to the period after hot work, so it "
                    "stays withdrawn."
                )
            # Restoring brings the check back live at its site,
            # so the same site-life rule as recording it applies:
            # a check dated after the site closed (withdrawn
            # before closure, so closure was not blocked) stays
            # withdrawn.
            life = self._fw_site_life_error(
                conn,
                watch["site"],
                str(check["checked_at"]),
                "fire watch check",
            )
            if life:
                errors.append(life)
        if restore and check is not None:
            dup = self._fw_standing_check(
                conn,
                watch,
                str(check["checked_at"]),
                str(check["checked_by"]),
                check["id"],
            )
            if dup is not None:
                errors.append(
                    "Restoring this check would count the same round "
                    f"twice; the standing check by {dup['checked_by']} "
                    "at "
                    f"{dup['checked_at']} already records it, so "
                    "withdraw that one first."
                )
        if errors:
            return self._fw_refusal(watch, errors)
        assert check is not None
        event = (
            f"{'Restored' if restore else 'Withdrawn'} "
            f"{f['event_date'].strip()} by {f['actor'].strip()}: "
            f"{f['reason'].strip()}"
        )
        note = (check["correction_note"] + " " + event).strip()
        if restore:
            conn.execute(
                "UPDATE fire_watch_checks SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, check["id"]),
            )
        else:
            conn.execute(
                "UPDATE fire_watch_checks SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (
                    (
                        f"{f['reason'].strip()} ({f['actor'].strip()}, "
                        f"{f['event_date'].strip()})"
                    ),
                    note,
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
        if not changes:
            return self._fw_refusal(
                watch,
                [
                    (
                        f"Check {at_text} by {by} already stands with "
                        f"result {result}; a correction that changes "
                        "nothing is not recorded, so nothing was stored."
                    )
                ],
            )
        note_text = (
            f"Corrected {f['event_date'].strip()} by {f['actor'].strip()}: "
            + "; ".join(changes)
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
                "withdraw_reason",
                "correction_note",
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
                    csv_cell(c["withdraw_reason"]),
                    csv_cell(c["correction_note"]),
                ]
            )
        return self.download("fire-watch-checks.csv", buf.getvalue())
