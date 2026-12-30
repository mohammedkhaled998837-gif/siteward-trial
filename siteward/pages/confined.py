"""Confined-space entry log, completing the existing permit.

Construction confined-space entry is governed by 29 CFR 1926
Subpart AA: the attendant stays outside for the duration
(1926.1204(f)), the entry supervisor signs the permit before
entry and its duration may not exceed the time required for the
task (1926.1205), and the permit names the entrants, the
attendant, the entry supervisor, rescue services, and the
atmospheric test results with tester names and times
(1926.1206).  Links:
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1204
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1205
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206

This log hangs off a confined-space permit already issued on the
Permits screen — it is not a second permit register.  Atmospheric
limits are entered by the manager for each reading, from the
program or standard they cite; the program holds no limit of its
own and preselects none.  An entry whose reading is beyond its
entered limit is refused by name and nothing is stored, and the
attendant may not also be an entrant.
"""

from decimal import Decimal, InvalidOperation
from typing import cast

from .common import Connection, Fields, Files, Response, Row, esc
from .confined_actions import (
    ConfinedActionsMixin,
    _inside_conflicts,
    _moment,
    _status,
)
from .confined_board import ConfinedBoardMixin

_COMPARISONS = ("at_least", "at_most")


def _names(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


class ConfinedMixin(ConfinedBoardMixin, ConfinedActionsMixin):
    def _confined_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT e.*, p.permit_id AS permit_ref, p.site AS permit_site "
                "FROM confined_entries e JOIN permits p ON p.id=e.permit_pk "
                "ORDER BY e.entered_at DESC, e.id DESC"
            ).fetchall(),
        )

    def _confined_readings(self, conn: Connection, pk: object) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT * FROM confined_readings WHERE entry_pk=? ORDER BY id",
                (pk,),
            ).fetchall(),
        )

    def confined_entries(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._confined_create(conn, f)
        return self._confined_page(conn)

    def _confined_page(
        self, conn: Connection, errors: list[str] | None = None
    ) -> Response:
        rows = self._confined_rows(conn)
        live = [r for r in rows if not r["withdrawn"]]
        open_rows = [r for r in live if not r["exited_at"]]
        inside = sum(len(_names(r["entrants"])) for r in open_rows)
        closed = sum(1 for r in live if r["exited_at"])
        rows_html = ""
        for r in rows:
            readings = self._confined_readings(conn, r["id"])
            reading_text = "; ".join(
                f"{x['substance']} {x['measured_value']} {x['unit']} "
                f"({x['comparison']} {x['limit_value']} {x['unit']}, "
                f"tested by {x['tester']} at {x['tested_at']}) "
                "within entered limit"
                for x in readings
            )
            rows_html += (
                f"<tr><td><a href='/confined-entries/{r['id']}'>"
                f"{esc(r['entry_id'])}</a></td>"
                f"<td>{esc(r['permit_ref'])}</td><td>{esc(r['space'])}</td>"
                f"<td>{esc(r['entrants'])}</td><td>{esc(r['attendant'])}</td>"
                f"<td>{esc(r['entry_supervisor'])}</td>"
                f"<td>{esc(r['entered_at'])}</td>"
                f"<td>{esc(r['exited_at'] or 'still inside')}</td>"
                f"<td>{esc(reading_text)}</td><td>{_status(r)}</td></tr>"
            )
        body = (
            "<h1>Confined-space entries</h1>"
            "<p>Each entry hangs off a confined-space permit already "
            "issued on the Permits screen (29 CFR 1926 Subpart AA): "
            "entrants by name, the attendant outside, the entry "
            "supervisor, rescue services, and atmospheric readings "
            "against limits you enter for each reading — the program "
            "holds no limit of its own. An entry with a reading "
            "beyond its entered limit is refused and nothing is "
            "stored.</p>"
            f"<div class='card'><b>inside now: {inside}</b> · "
            f"open entries: {len(open_rows)} · "
            f"closed entries: {closed}</div>"
            + (self.errors_block(errors) if errors else "")
            + "<p><a href='/confined-entries.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Record entry</h2>"
            "<label>Entry ID</label><input name='entry_id'>"
            "<label>Confined-space permit ID</label><input name='permit_id'>"
            "<label>Space</label><input name='space'>"
            "<label>Entrants (; separated)</label><input name='entrants'>"
            "<label>Attendant (stays outside)</label><input name='attendant'>"
            "<label>Entry supervisor</label><input name='entry_supervisor'>"
            "<label>Entered at (YYYY-MM-DD HH:MM)</label>"
            "<input name='entered_at'>"
            "<label>Rescue services and how to summon them</label>"
            "<input name='rescue'>"
            "<label>Atmospheric readings, one per line: substance,"
            "measured,at_least or at_most,entered limit,unit,tester,"
            "tested at (YYYY-MM-DD HH:MM)</label>"
            "<textarea name='readings'></textarea>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record entry</button></form>"
            "<table><tr><th>Entry</th><th>Permit</th><th>Space</th>"
            "<th>Entrants</th><th>Attendant</th><th>Supervisor</th>"
            "<th>In</th><th>Out</th><th>Readings</th><th>Status</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Confined-space entries", body)

    def _parse_readings(
        self, text: str
    ) -> tuple[list[tuple[str, str, str, str, str, str, str]], list[str]]:
        readings: list[tuple[str, str, str, str, str, str, str]] = []
        errors: list[str] = []
        lines = [line for line in text.splitlines() if line.strip()]
        if not lines:
            errors.append(
                "readings is empty: enter at least one atmospheric "
                "reading with its entered limit (1926.1206)."
            )
            return readings, errors
        for number, line in enumerate(lines, 1):
            parts = [part.strip() for part in line.split(",")]
            if len(parts) != 7 or any(not part for part in parts):
                errors.append(
                    f"reading {number} is incomplete: substance, measured, "
                    "at_least or at_most, entered limit, unit, tester and "
                    "tested-at are all required; nothing was stored."
                )
                continue
            substance, measured, comparison, limit, unit, tester, tested = parts
            if comparison not in _COMPARISONS:
                errors.append(
                    f"reading {number} comparison '{comparison}' is not "
                    "at_least or at_most; choose how the entered limit "
                    "applies."
                )
                continue
            try:
                measured_d = Decimal(measured)
                limit_d = Decimal(limit)
            except InvalidOperation:
                errors.append(
                    f"reading {number} measured/limit is not a number "
                    f"('{measured}' / '{limit}')."
                )
                continue
            if not (measured_d.is_finite() and limit_d.is_finite()):
                errors.append(f"reading {number} measured/limit is not finite.")
                continue
            if _moment(tested) is None:
                errors.append(
                    f"reading {number} tested-at '{tested}' is not a valid "
                    "YYYY-MM-DD HH:MM moment."
                )
                continue
            beyond = (
                measured_d > limit_d
                if comparison == "at_most"
                else measured_d < limit_d
            )
            if beyond:
                errors.append(
                    f"reading {number} ({substance} {measured} {unit}) is "
                    f"beyond its entered limit ({comparison} {limit} "
                    f"{unit}); entry refused, nobody is recorded inside."
                )
                continue
            readings.append(
                (substance, measured, comparison, limit, unit, tester, tested)
            )
        return readings, errors

    def _confined_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "entry_id",
            "permit_id",
            "space",
            "entrants",
            "attendant",
            "entry_supervisor",
            "entered_at",
            "rescue",
            "readings",
        )
        values = {key: f.get(key, "").strip() for key in keys}
        errors = [
            f"{key} is empty: enter it; nothing was stored."
            for key in keys
            if not values[key]
        ]
        entrants = _names(values["entrants"])
        if values["entrants"] and not entrants:
            errors.append("entrants names nobody: name each entrant.")
        lowered = [name.lower() for name in entrants]
        if len(set(lowered)) != len(lowered):
            errors.append(
                "entrants lists the same person twice; each entrant is "
                "named once so the headcount is exact."
            )
        if values["attendant"] and values["attendant"].lower() in lowered:
            errors.append(
                f"attendant '{values['attendant']}' is also listed as an "
                "entrant; the attendant stays outside (1926.1204(f))."
            )
        entered = _moment(values["entered_at"]) if values["entered_at"] else None
        if values["entered_at"] and entered is None:
            errors.append(
                f"entered_at '{values['entered_at']}' is not a valid "
                "YYYY-MM-DD HH:MM moment."
            )
        permit = None
        if values["permit_id"]:
            permit = conn.execute(
                "SELECT * FROM permits WHERE lower(permit_id)=lower(?)",
                (values["permit_id"],),
            ).fetchone()
            if permit is None:
                errors.append(
                    f"permit '{values['permit_id']}' is not recorded; issue "
                    "the confined-space permit first, then log the entry "
                    "against it."
                )
            elif permit["type"] != "confined_space":
                errors.append(
                    f"permit '{permit['permit_id']}' is a {permit['type']} "
                    "permit, not a confined-space permit; entry refused."
                )
            elif permit["state"] in (
                "closed",
                "cancelled",
                "cancelled_retained",
                "terminated",
            ):
                errors.append(
                    f"permit '{permit['permit_id']}' is {permit['state']}; "
                    "no new entry is logged against a finished permit."
                )
        if values["entry_id"]:
            existing = conn.execute(
                "SELECT entry_id FROM confined_entries WHERE lower(entry_id)=lower(?)",
                (values["entry_id"],),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"entry '{existing['entry_id']}' is already recorded; "
                    "the same entry is not logged twice."
                )
        for name in _inside_conflicts(conn, entrants):
            errors.append(
                f"entrant '{name}' is already inside on an open entry; "
                "the same person is not counted inside twice."
            )
        if permit is not None and entered is not None:
            starts = _moment(str(permit["starts_at"]).replace("T", " "))
            ends = _moment(str(permit["ends_at"]).replace("T", " "))
            if (
                starts is not None
                and ends is not None
                and not (starts <= entered <= ends)
            ):
                errors.append(
                    f"entered_at '{values['entered_at']}' is outside the "
                    f"permit window {permit['starts_at']} to "
                    f"{permit['ends_at']}; entry refused."
                )
        readings, reading_errors = self._parse_readings(values["readings"])
        errors.extend(reading_errors)
        if errors or permit is None:
            return self._confined_page(conn, errors)
        cur = conn.execute(
            "INSERT INTO confined_entries(entry_id, permit_pk, space, "
            "entrants, attendant, entry_supervisor, entered_at, rescue, "
            "notes) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                values["entry_id"],
                permit["id"],
                values["space"],
                ";".join(entrants),
                values["attendant"],
                values["entry_supervisor"],
                values["entered_at"],
                values["rescue"],
                f.get("notes", "").strip(),
            ),
        )
        for reading in readings:
            conn.execute(
                "INSERT INTO confined_readings(entry_pk, substance, "
                "measured_value, comparison, limit_value, unit, tester, "
                "tested_at) VALUES (?,?,?,?,?,?,?,?)",
                (cur.lastrowid, *reading),
            )
        conn.commit()
        return self.redirect(f"/confined-entries/{cur.lastrowid}")
