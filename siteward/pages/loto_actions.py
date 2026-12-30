"""Lockout/tagout detail actions: release, reopen, withdraw/
restore and CSV export.  Split from loto.py by job; LotoMixin
inherits this.
"""

import csv
import io

from .common import (
    MOMENT_FMT,
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    moment,
    reason_actor_form,
)
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

_FMT = MOMENT_FMT
_moment = moment


def _status(entry: Row) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    return "released" if entry["released_at"] else "still locked"


class LotoActionsMixin(ReasonErrorsMixin):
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
            if entry["released_by"].strip().lower() != (
                entry["applied_by"].strip().lower()
            ):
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
                + self._loto_form(
                    "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
                )
            )
        else:
            body += self._loto_form(
                "reopen", "Reopen release", ("reason", "actor", "event_date")
            ) + self._loto_form(
                "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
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
        if form == "release":
            return self._loto_release(conn, entry, f)
        if form == "reopen":
            return self._loto_reopen(conn, entry, f)
        if form == "withdraw":
            return self._loto_withdraw(conn, entry, f)
        return self._loto_refusal(entry, [f"Unknown form '{form}'."])

    def _loto_release(self, conn: Connection, entry: Row, f: Fields) -> Response:
        released_text = f.get("released_at", "").strip()
        released_by = f.get("released_by", "").strip()
        errors = []
        if entry["released_at"]:
            errors.append(
                f"{entry['lock_id']} was already released at "
                f"{entry['released_at']} by {entry['released_by']}; "
                "reopen the release with a reason before releasing again."
            )
        released = _moment(released_text) if released_text else None
        if not released_text:
            errors.append(
                "released_at is empty; enter it — it is never filled in for you."
            )
        elif released is None:
            errors.append(
                f"released_at '{released_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        if released is not None:
            future = self.future_event_date_error(released_text[:10], "released_at")
            if future:
                errors.append(future)
        applied = _moment(entry["applied_at"])
        if released is not None and applied is not None and released < applied:
            errors.append(
                f"released_at {released_text} is before applied_at "
                f"{entry['applied_at']}; check the release time."
            )
        if not released_by:
            errors.append(
                "released_by is empty; enter it — it is never filled in for you."
            )
        if errors:
            return self._loto_refusal(entry, errors)
        conn.execute(
            "UPDATE loto_entries SET released_at=?, released_by=? WHERE id=?",
            (released_text, released_by, entry["id"]),
        )
        return self.redirect(f"/loto/{entry['id']}")

    def _loto_reopen(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not entry["released_at"]:
            errors.append(
                f"{entry['lock_id']} has not been released; there is "
                "no release to reopen."
            )
        present = self._already_locked(
            conn,
            str(entry["site_id"]),
            entry["equipment"],
            entry["energy_source"],
            entry["isolation_point"],
            entry["applied_by"],
            entry["id"],
        )
        if present is not None:
            errors.append(
                f"{present['applied_by']} already has {present['lock_id']} "
                f"on {present['equipment']} at {present['isolation_point']}; "
                "reopening this release would count one lock twice."
            )
        if errors:
            return self._loto_refusal(entry, errors)
        note = (
            f"Release {entry['released_at']} by {entry['released_by']} "
            f"reopened: {f['reason'].strip()} ({f['actor'].strip()}, "
            f"{f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE loto_entries SET released_at='', released_by='', "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (note, note, entry["id"]),
        )
        return self.redirect(f"/loto/{entry['id']}")

    def _loto_withdraw(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._loto_refusal(entry, errors)
        conn.execute(
            "UPDATE loto_entries SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                entry["id"],
            ),
        )
        return self.redirect(f"/loto/{entry['id']}")

    def _loto_restore(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not entry["withdrawn"]:
            errors.append(f"Entry {entry['lock_id']} is not withdrawn.")
        if not entry["released_at"]:
            present = self._already_locked(
                conn,
                str(entry["site_id"]),
                entry["equipment"],
                entry["energy_source"],
                entry["isolation_point"],
                entry["applied_by"],
                entry["id"],
            )
            if present is not None:
                errors.append(
                    f"{present['applied_by']} already has "
                    f"{present['lock_id']} on {present['equipment']} "
                    f"at {present['isolation_point']}; restoring "
                    "this entry would count one lock twice."
                )
        if errors:
            return self._loto_refusal(entry, errors)
        conn.execute(
            "UPDATE loto_entries SET withdrawn=0, withdraw_reason='' WHERE id=?",
            (entry["id"],),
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
                    )
                ]
            )
        return self.download("loto.csv", out.getvalue())
