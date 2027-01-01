"""Lockout/tagout detail actions: release, reopen, withdraw/
restore and CSV export.  Split from loto.py by job; LotoMixin
inherits this.
"""

import csv
import io
from datetime import datetime

from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    reason_actor_form,
)
from .drills_actions import csv_cell
from .loto_transfer_actions import _FMT as _FMT
from .loto_transfer_actions import LotoTransferActionsMixin
from .loto_transfer_actions import _moment as _moment
from .loto_transfer_actions import _status as _status


class LotoActionsMixin(LotoTransferActionsMixin):
    # LotoMixin provides these; declared for the type checker.
    def _loto_entry(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _loto_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _already_locked(
        self,
        conn: Connection,
        site_id: str,
        equipment: str,
        energy_source: str,
        isolation_point: str,
        applied_by: str,
        exclude_pk: object = 0,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> Row | None:
        raise NotImplementedError

    # -- detail + actions -----------------------------------------------
    def loto_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        entry = self._loto_entry(conn, pk)
        if entry is None:
            return self.html("Lockout/tagout", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._loto_action(conn, entry, f)
        released = "not released"
        if entry["released_at"]:
            released = (
                f"released by {esc(entry['released_by'])} "
                f"at {esc(entry['released_at'])}"
            )
            if identity_key(entry["released_by"]) != identity_key(entry["applied_by"]):
                released += (
                    " — not the person who applied it; check your "
                    "energy-control procedure for who may remove it"
                )
        body = (
            f"<h1>{esc(entry['lock_id'])} — {esc(entry['equipment'])}</h1>"
            f"<p>{esc(entry['device_kind'])} · Site: "
            f"{esc(entry['site_name'])}<br>"
            f"Energy source (as entered): {esc(entry['energy_source'])}<br>"
            f"Isolation point: {esc(entry['isolation_point'])}<br>"
            f"Work: {esc(entry['work_task'])}<br>"
            f"Applied by {esc(entry['applied_by'])} "
            f"at {esc(entry['applied_at'])} · {released}<br>"
            f"Status: <b>{_status(entry)}</b>"
            + (f" ({esc(entry['withdraw_reason'])})" if entry["withdrawn"] else "")
            + "</p>"
            + (f"<p>{esc(entry['notes'])}</p>" if entry["notes"] else "")
            + (
                f"<p>{esc(entry['correction_note'])}</p>"
                if entry["correction_note"]
                else ""
            )
            + "<p><a href='/loto'>All lockout/tagout entries</a></p>"
        )
        if entry["withdrawn"]:
            body += self._loto_form(
                "restore", "Restore entry", ("reason", "actor", "event_date")
            )
        elif not entry["released_at"]:
            body += (
                "<form method='post' class='card'><h2>Release lock/tag</h2>"
                "<input type='hidden' name='form' value='release'>"
                "<label>Release time (YYYY-MM-DD HH:MM)</label>"
                "<input name='released_at'>"
                "<label>Released by</label><input name='released_by'>"
                "<button>Release</button></form>"
                "<form method='post' class='card'>"
                "<h2>Transfer lock/tag at shift handover</h2>"
                "<input type='hidden' name='form' value='transfer'>"
                "<label>Transferred to</label>"
                "<input name='transferred_to'>"
                "<label>Transfer time (YYYY-MM-DD HH:MM)</label>"
                "<input name='transferred_at'>"
                "<label>Reason</label><input name='reason'>"
                "<button>Transfer</button></form>"
                + self._loto_form(
                    "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
                )
            )
        else:
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct released-by name</h2>"
                "<input type='hidden' name='form' "
                "value='correct_released_by'>"
                "<label>Released by</label>"
                f"<input name='released_by' "
                f"value='{esc(entry['released_by'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Event date</label><input name='event_date'>"
                "<button>Correct name</button></form>"
                + self._loto_form(
                    "reopen", "Reopen release", ("reason", "actor", "event_date")
                )
                + self._loto_form(
                    "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
                )
            )
        return self.html(f"{entry['lock_id']} — lockout/tagout", body)

    @staticmethod
    def _loto_form(form: str, title: str, fields: tuple[str, ...]) -> str:
        return reason_actor_form(form, title, fields)

    def _loto_refusal(self, entry: Row, errors: list[str]) -> Response:
        return self.html(
            "Lockout/tagout",
            self.errors_block(errors)
            + f"<p><a href='/loto/{entry['id']}'>Back to entry</a></p>",
        )

    def _loto_action(self, conn: Connection, entry: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form == "restore":
            return self._loto_restore(conn, entry, f)
        if entry["withdrawn"]:
            return self._loto_refusal(
                entry,
                [
                    (
                        f"Entry {entry['lock_id']} is withdrawn "
                        f"({entry['withdraw_reason']}); restore it "
                        "before releasing it."
                    )
                ],
            )
        if form == "transfer":
            return self._loto_transfer(conn, entry, f)
        if form == "correct_released_by":
            return self._loto_correct_released_by(conn, entry, f)
        if form == "release":
            return self._loto_release(conn, entry, f)
        if form == "reopen":
            return self._loto_reopen(conn, entry, f)
        if form == "withdraw":
            return self._loto_withdraw(conn, entry, f)
        return self._loto_refusal(entry, [f"Unknown form '{form}'."])

    def _loto_moment_life_error(
        self, conn: Connection, entry: Row, moment_text: str, what: str
    ) -> str:
        # A handover and a release are happened moments at the
        # site, like applying the lock: the same site-life rule
        # as recording the entry applies, so neither is dated
        # after the site closed (or before it opened).
        if not moment_text or _moment(moment_text) is None:
            return ""
        site = conn.execute(
            "SELECT * FROM sites WHERE id=?", (entry["site_id"],)
        ).fetchone()
        return self.lifecycle_error(site, moment_text[:10], what)

    @staticmethod
    def _standing_transfer(entry: Row) -> datetime | None:
        # The moment the current holder received the lock at the
        # standing handover, or None when it was never transferred
        # (or was transferred before the moment was recorded as a
        # column: unknown, not a refusal).
        try:
            text = str(entry["transferred_at"] or "")
        except IndexError:
            return None
        return _moment(text) if text else None

    def _loto_withdraw(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._loto_refusal(entry, errors)
        note = (
            f"Withdrawn: {f['reason'].strip()} ({f['actor'].strip()}, "
            f"{f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE loto_entries SET withdrawn=1, withdraw_reason=?, "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                note,
                note,
                entry["id"],
            ),
        )
        return self.redirect(f"/loto/{entry['id']}")

    def _loto_restore(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not entry["withdrawn"]:
            errors.append(f"Entry {entry['lock_id']} is not withdrawn.")
        # A released entry brings its whole interval back, so it
        # is checked over [applied_at, released_at) too, not only
        # while unreleased.
        present = self._already_locked(
            conn,
            str(entry["site_id"]),
            entry["equipment"],
            entry["energy_source"],
            entry["isolation_point"],
            entry["applied_by"],
            entry["id"],
            start=_moment(entry["applied_at"]),
            end=_moment(entry["released_at"]) if entry["released_at"] else None,
        )
        if present is not None:
            errors.append(
                f"{present['applied_by']} already has "
                f"{present['lock_id']} on {present['equipment']} "
                f"at {entry['isolation_point']} "
                f"from {present['applied_at']} to "
                f"{present['released_at'] or 'still locked'}; restoring "
                "this entry would count one person with two locks "
                "on the same point over the same minutes."
            )
        # Restoring brings the entry back live at its site, so the
        # same site-life rule as recording it applies: an entry
        # applied after the site closed (withdrawn before closure,
        # so closure was not blocked) stays withdrawn.
        site = conn.execute(
            "SELECT * FROM sites WHERE id=?", (entry["site_id"],)
        ).fetchone()
        problem = self.lifecycle_error(
            site, str(entry["applied_at"])[:10], "lockout/tagout entry"
        )
        if problem:
            errors.append(problem)
        # A transferred entry also brings its handover moment
        # back live, so a transfer dated after the site closed
        # (the entry withdrawn before closure, so closure was
        # not blocked) stays withdrawn too.
        problem = self._loto_moment_life_error(
            conn, entry, str(entry["transferred_at"] or ""), "lockout/tagout transfer"
        )
        if problem:
            errors.append(problem)
        # A released entry also brings its release moment back
        # live, so a release dated after the site closed (the
        # entry withdrawn before closure, so closure was not
        # blocked) stays withdrawn too.
        problem = self._loto_moment_life_error(
            conn, entry, str(entry["released_at"] or ""), "lockout/tagout release"
        )
        if problem:
            errors.append(problem)
        # A transferred entry likewise brings its handover moment
        # back live, so a transfer dated after the site closed
        # stays withdrawn too.
        problem = self._loto_moment_life_error(
            conn,
            entry,
            str(entry["transferred_at"] or ""),
            "lockout/tagout transfer",
        )
        if problem:
            errors.append(problem)
        if errors:
            return self._loto_refusal(entry, errors)
        note = (
            f"Restored: {f['reason'].strip()} ({f['actor'].strip()}, "
            f"{f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE loto_entries SET withdrawn=0, withdraw_reason='', "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (note, note, entry["id"]),
        )
        return self.redirect(f"/loto/{entry['id']}")

    # -- export -----------------------------------------------------------
    def loto_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "lock_id",
                "site",
                "equipment",
                "energy_source",
                "isolation_point",
                "device_kind",
                "applied_by",
                "applied_at",
                "work_task",
                "released_at",
                "released_by",
                "status",
                "notes",
                "correction_note",
                "withdraw_reason",
            ]
        )
        for r in reversed(self._loto_rows(conn)):
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["lock_id"],
                        r["site_name"],
                        r["equipment"],
                        r["energy_source"],
                        r["isolation_point"],
                        r["device_kind"],
                        r["applied_by"],
                        r["applied_at"],
                        r["work_task"],
                        r["released_at"],
                        r["released_by"],
                        _status(r),
                        r["notes"],
                        r["correction_note"],
                        r["withdraw_reason"],
                    )
                ]
            )
        return self.download("loto.csv", out.getvalue())
