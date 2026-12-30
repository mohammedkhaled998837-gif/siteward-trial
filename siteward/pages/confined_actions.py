"""Confined-space entry detail actions and CSV export.

Split from confined.py by job; ConfinedMixin inherits this.
"""

import csv
import io

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc, moment
from .drills_actions import csv_cell

_moment = moment


def _inside_conflicts(
    conn: Connection, entrants: list[str], exclude_pk: object = None
) -> list[str]:
    """Entrants already inside another open entry, by recorded name."""
    wanted = {name.lower() for name in entrants}
    conflicts: list[str] = []
    rows = conn.execute(
        "SELECT id, entrants FROM confined_entries WHERE withdrawn=0 AND exited_at=''"
    ).fetchall()
    for row in rows:
        if exclude_pk is not None and row["id"] == exclude_pk:
            continue
        for name in row["entrants"].split(";"):
            if name.strip().lower() in wanted and name.strip() not in conflicts:
                conflicts.append(name.strip())
    return conflicts


def _status(entry: Row) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    return "closed" if entry["exited_at"] else "open"


class ConfinedActionsMixin(PageMixin):
    # ConfinedMixin provides these; declared for the type checker.
    def _confined_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _confined_readings(self, conn: Connection, pk: object) -> list[Row]:
        raise NotImplementedError

    def confined_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        entry = conn.execute(
            "SELECT e.*, p.permit_id AS permit_ref FROM confined_entries e "
            "JOIN permits p ON p.id=e.permit_pk WHERE e.id=?",
            (pk,),
        ).fetchone()
        if entry is None:
            return self.html(
                "Confined-space entry", "<h1>Not found</h1>", "404 Not Found"
            )
        if method == "POST":
            return self._confined_action(conn, entry, f)
        readings = self._confined_readings(conn, entry["id"])
        reading_rows = "".join(
            f"<tr><td>{esc(x['substance'])}</td>"
            f"<td>{esc(x['measured_value'])} {esc(x['unit'])}</td>"
            f"<td>{esc(x['comparison'])} {esc(x['limit_value'])} "
            f"{esc(x['unit'])}</td><td>within entered limit</td>"
            f"<td>{esc(x['tester'])}</td><td>{esc(x['tested_at'])}</td></tr>"
            for x in readings
        )
        body = (
            f"<h1>{esc(entry['entry_id'])} — {esc(entry['space'])}</h1>"
            f"<p>Permit {esc(entry['permit_ref'])} · entrants "
            f"{esc(entry['entrants'])} · attendant "
            f"{esc(entry['attendant'])} · entry supervisor "
            f"{esc(entry['entry_supervisor'])}<br>"
            f"In: {esc(entry['entered_at'])} · out: "
            f"{esc(entry['exited_at'] or 'still inside')}"
            + (
                f" (recorded by {esc(entry['exited_by'])})"
                if entry["exited_by"]
                else ""
            )
            + f"<br>Rescue: {esc(entry['rescue'])}<br>"
            f"Status: <b>{_status(entry)}</b>"
            + (f" ({esc(entry['withdraw_reason'])})" if entry["withdrawn"] else "")
            + "</p>"
            "<table><tr><th>Substance</th><th>Measured</th>"
            "<th>Entered limit</th><th>Result</th><th>Tester</th>"
            "<th>Tested at</th></tr>" + reading_rows + "</table>"
            "<p><a href='/confined-entries'>All confined-space entries</a></p>"
        )
        if entry["withdrawn"]:
            body += self._confined_form("restore", "Restore entry", ("reason",))
        elif not entry["exited_at"]:
            body += self._confined_form(
                "exit", "Record exit (all entrants out)", ("exited_at", "actor")
            )
            body += self._confined_form("withdraw", "Withdraw entry", ("reason",))
        else:
            body += self._confined_form("reopen", "Reopen exit", ("reason",))
            body += self._confined_form("withdraw", "Withdraw entry", ("reason",))
        return self.html("Confined-space entry", body)

    @staticmethod
    def _confined_form(form: str, title: str, fields: tuple[str, ...]) -> str:
        inputs = "".join(
            f"<label>{name}</label><input name='{name}'>" for name in fields
        )
        return (
            f"<form method='post' class='card'><h2>{title}</h2>"
            f"<input type='hidden' name='form' value='{form}'>"
            + inputs
            + f"<button>{title}</button></form>"
        )

    def _confined_action(self, conn: Connection, entry: Row, f: Fields) -> Response:
        form = f.get("form", "")
        errors: list[str] = []
        if form == "exit":
            exited_at = f.get("exited_at", "").strip()
            actor = f.get("actor", "").strip()
            exited = _moment(exited_at)
            entered = _moment(entry["entered_at"])
            if entry["withdrawn"] or entry["exited_at"]:
                errors.append("this entry is not open; exit is not recorded twice.")
            if exited is None:
                errors.append(
                    f"exited_at '{exited_at}' is not a valid YYYY-MM-DD HH:MM moment."
                )
            elif entered is not None and exited < entered:
                errors.append("exited_at is before the entry time; nothing was stored.")
            if not actor:
                errors.append("actor is empty: name who recorded the exit.")
            if errors:
                return self.html(
                    "Confined-space entry",
                    self.errors_block(errors)
                    + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
                )
            conn.execute(
                "UPDATE confined_entries SET exited_at=?, exited_by=? WHERE id=?",
                (exited_at, actor, entry["id"]),
            )
        elif form in ("withdraw", "restore", "reopen"):
            reason = f.get("reason", "").strip()
            if not reason:
                errors.append(f"reason is empty: a {form} needs its reason.")
            if form == "withdraw" and entry["withdrawn"]:
                errors.append("this entry is already withdrawn.")
            if form == "restore" and not entry["withdrawn"]:
                errors.append("this entry is not withdrawn.")
            if form == "reopen" and (entry["withdrawn"] or not entry["exited_at"]):
                errors.append("only a closed entry can be reopened.")
            if form == "reopen" or (form == "restore" and not entry["exited_at"]):
                names = [
                    part.strip()
                    for part in entry["entrants"].split(";")
                    if part.strip()
                ]
                for name in _inside_conflicts(conn, names, entry["id"]):
                    errors.append(
                        f"entrant '{name}' is already inside on an open "
                        "entry; this entry is not reopened over them, so "
                        "the headcount does not double."
                    )
            if errors:
                return self.html(
                    "Confined-space entry",
                    self.errors_block(errors)
                    + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
                )
            if form == "withdraw":
                conn.execute(
                    "UPDATE confined_entries SET withdrawn=1, "
                    "withdraw_reason=? WHERE id=?",
                    (reason, entry["id"]),
                )
            elif form == "restore":
                conn.execute(
                    "UPDATE confined_entries SET withdrawn=0, "
                    "withdraw_reason='' WHERE id=?",
                    (entry["id"],),
                )
            else:
                conn.execute(
                    "UPDATE confined_entries SET exited_at='', exited_by='', "
                    "correction_note=? WHERE id=?",
                    (f"exit reopened: {reason}", entry["id"]),
                )
        else:
            return self.html(
                "Confined-space entry",
                self.errors_block([f"form '{form}' is not an entry action."])
                + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
            )
        conn.commit()
        return self.redirect(f"/confined-entries/{entry['id']}")

    def confined_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "entry_id",
                "permit_id",
                "space",
                "entrants",
                "attendant",
                "entry_supervisor",
                "entered_at",
                "exited_at",
                "status",
                "substance",
                "measured_value",
                "comparison",
                "limit_value",
                "unit",
                "result",
                "tester",
                "tested_at",
            ]
        )
        for r in self._confined_rows(conn):
            for x in self._confined_readings(conn, r["id"]):
                writer.writerow(
                    [
                        csv_cell(r["entry_id"]),
                        csv_cell(r["permit_ref"]),
                        csv_cell(r["space"]),
                        csv_cell(r["entrants"]),
                        csv_cell(r["attendant"]),
                        csv_cell(r["entry_supervisor"]),
                        r["entered_at"],
                        r["exited_at"],
                        _status(r),
                        csv_cell(x["substance"]),
                        x["measured_value"],
                        x["comparison"],
                        x["limit_value"],
                        csv_cell(x["unit"]),
                        "within entered limit",
                        csv_cell(x["tester"]),
                        x["tested_at"],
                    ]
                )
        return self.download("confined-entries.csv", out.getvalue())
