"""Confined-space entry detail actions and CSV export.

Split from confined.py by job; ConfinedMixin inherits this.
"""

import csv
import io

from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row, esc
from .confined_action import ConfinedActionMixin
from .confined_helpers import (
    _attendant_conflicts as _attendant_conflicts,
)
from .confined_helpers import (
    _entry_interval as _entry_interval,
)
from .confined_helpers import (
    _entry_overlaps as _entry_overlaps,
)
from .confined_helpers import (
    _inside_conflicts as _inside_conflicts,
)
from .confined_helpers import (
    _moment as _moment,
)
from .confined_helpers import _status as _status
from .confined_helpers import correction_history as correction_history
from .drills_actions import csv_cell


class ConfinedActionsMixin(ConfinedActionMixin):
    def _confined_site_error(
        self, conn: Connection, site_name: str, day: str, what: str
    ) -> str:
        """Refusal when an entry or exit falls outside site life.

        The permit names its site in text; the site row is found
        by identity so a respelled site name still guards.
        """
        site = next(
            (
                row
                for row in conn.execute("SELECT * FROM sites ORDER BY id")
                if identity_key(str(row["name"])) == identity_key(site_name)
            ),
            None,
        )
        return self.lifecycle_error(site, day, what)

    # ConfinedMixin provides these; declared for the type checker.
    def _confined_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _confined_readings(self, conn: Connection, pk: object) -> list[Row]:
        raise NotImplementedError

    def _duplicate_live_entry(
        self,
        conn: Connection,
        permit_pk: object,
        values: dict[str, str],
        entrants: list[str],
        notes: str,
        readings: list[tuple[str, str, str, str, str, str, str]],
        exclude_pk: object = None,
    ) -> str:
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
            + "".join(
                "<p>"
                + (
                    "attendant"
                    if a["event"] == "attendant_changed"
                    else "entry supervisor"
                )
                + f" changed {esc(a['event_date'])}: {esc(a['detail'])}</p>"
                for a in conn.execute(
                    "SELECT event, event_date, detail FROM audit_log "
                    "WHERE entity='confined_entry' AND entity_id=? "
                    "AND event IN ('attendant_changed', 'supervisor_changed') "
                    "ORDER BY id",
                    (entry["entry_id"],),
                ).fetchall()
            )
            + (
                f"<p>History: {esc(entry['correction_note'])}</p>"
                if entry["correction_note"]
                else ""
            )
            + "<table><tr><th>Substance</th><th>Measured</th>"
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
            body += self._confined_form(
                "attendant", "Change attendant", ("attendant", "reason")
            )
            body += self._confined_form(
                "correct_supervisor",
                "Correct entry supervisor name",
                ("entry_supervisor", "reason"),
            )
            body += self._confined_form("withdraw", "Withdraw entry", ("reason",))
        else:
            body += self._confined_form(
                "correct_attendant",
                "Correct attendant name",
                ("attendant", "reason"),
            )
            body += self._confined_form(
                "correct_supervisor",
                "Correct entry supervisor name",
                ("entry_supervisor", "reason"),
            )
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
                "correction_note",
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
                        csv_cell(correction_history(conn, r)),
                    ]
                )
        return self.download("confined-entries.csv", out.getvalue())
