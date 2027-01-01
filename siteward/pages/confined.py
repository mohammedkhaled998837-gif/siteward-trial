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

from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row, duplicate_id_error, esc
from .confined_actions import (
    ConfinedActionsMixin,
    _attendant_conflicts,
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
            if measured_d < 0 or limit_d < 0:
                # A concentration cannot be negative, and a
                # negative entered limit (the stray minus in
                # -19.5 for 19.5) makes the comparison clear
                # anything: 5.0% oxygen is not below -19.5, so
                # an oxygen-deficient space would read safe.
                # Zero stands: 0 ppm, and a 0 at_most limit, are
                # real readings.
                errors.append(
                    f"reading {number} ({substance} {measured} {unit}, "
                    f"{comparison} {limit} {unit}) is negative; an "
                    "atmospheric reading and its entered limit "
                    "cannot be below zero — check the sign. Entry "
                    "refused, nobody is recorded inside."
                )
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
        """Name a live entry identical to this one, if any.

        The same entry resubmitted under a new entry ID would count
        the entry (and its entrants) twice; a withdrawn entry does
        not block re-recording.
        """
        text_fields = {
            "space": values["space"],
            "entrants": ";".join(entrants),
            "attendant": values["attendant"],
            "entry_supervisor": values["entry_supervisor"],
            "entered_at": values["entered_at"],
            "rescue": values["rescue"],
            "notes": notes,
        }
        rows = conn.execute(
            "SELECT * FROM confined_entries WHERE permit_pk=? AND NOT withdrawn",
            (permit_pk,),
        ).fetchall()
        for other in rows:
            if exclude_pk is not None and other["id"] == exclude_pk:
                continue
            if any(
                identity_key(str(other[key])) != identity_key(value)
                for key, value in text_fields.items()
            ):
                continue
            other_readings = self._confined_readings(conn, other["id"])
            if len(other_readings) != len(readings):
                continue
            same = True
            for stored, new in zip(other_readings, readings, strict=True):
                substance, measured, comparison, limit, unit, tester, tested = new
                if (
                    identity_key(str(stored["substance"])) != identity_key(substance)
                    or Decimal(str(stored["measured_value"])) != Decimal(measured)
                    or stored["comparison"] != comparison
                    or Decimal(str(stored["limit_value"])) != Decimal(limit)
                    or identity_key(str(stored["unit"])) != identity_key(unit)
                    or identity_key(str(stored["tester"])) != identity_key(tester)
                    or identity_key(str(stored["tested_at"])) != identity_key(tested)
                ):
                    same = False
                    break
            if same:
                return (
                    f"this entry is identical to live entry "
                    f"'{other['entry_id']}' already recorded on this "
                    "permit; the same entry is not counted twice. "
                    "Record a different entry, or withdraw the "
                    "recorded one first if it was entered in error."
                )
        return ""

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
        lowered = [identity_key(name) for name in entrants]
        if len(set(lowered)) != len(lowered):
            errors.append(
                "entrants lists the same person twice; each entrant is "
                "named once so the headcount is exact."
            )
        if values["attendant"] and identity_key(values["attendant"]) in lowered:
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
        if entered is not None:
            future = self.future_event_date_error(
                values["entered_at"][:10], "entered_at"
            )
            if future:
                errors.append(future)
        permit = None
        if values["permit_id"]:
            # The permit ID is found by identity, not lower()
            # alone, so the standing permit typed with different
            # case or spacing still hangs the entry off it.
            permit = next(
                (
                    row
                    for row in conn.execute("SELECT * FROM permits ORDER BY id")
                    if identity_key(str(row["permit_id"]))
                    == identity_key(values["permit_id"])
                ),
                None,
            )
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
            elif permit["state"] == "draft":
                # The lifecycle is draft -> issued: a draft was
                # never issued, so it authorizes nobody inside,
                # however complete its window and controls read.
                errors.append(
                    f"permit '{permit['permit_id']}' is draft; it was "
                    "never issued, so no entry is logged against it "
                    "and nobody is recorded inside. Issue the "
                    "permit first."
                )
            elif permit["state"] == "suspended":
                # Issued, then suspended: the operations the
                # permit covered are stopped, so it authorizes
                # nobody inside until it stands issued again.
                errors.append(
                    f"permit '{permit['permit_id']}' is suspended; "
                    "its operations are stopped, so no entry is "
                    "logged against it and nobody is recorded "
                    "inside."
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
        duplicate = duplicate_id_error(
            conn,
            "confined_entries",
            "entry_id",
            values["entry_id"],
            "entry",
            "entry",
            verb="logged",
        )
        if duplicate:
            errors.append(duplicate)
        # The new entry is open-ended from entered_at, so it
        # overlaps a standing entry that ends after that moment,
        # even one already closed when this log is typed in late.
        for name, other_id, interval in _inside_conflicts(
            conn, entrants, start=entered
        ):
            errors.append(
                f"entrant '{name}' is already inside on entry "
                f"{other_id} ({interval}); the same person is not "
                "counted inside twice and nothing was saved."
            )
        errors += _attendant_conflicts(
            conn, entrants, values["attendant"], start=entered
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
            site_error = self._confined_site_error(
                conn,
                str(permit["site"]),
                values["entered_at"][:10],
                "confined entry",
            )
            if site_error:
                errors.append(site_error)
        readings, reading_errors = self._parse_readings(values["readings"])
        errors.extend(reading_errors)
        if entered is not None:
            # The readings recorded with an entry are the permit's
            # atmospheric test results, tested before entry: a
            # reading tested after entered_at had not happened when
            # the entrants went in, so it cannot clear the entry.
            # Tested in the entry minute itself stands.
            for substance, _m, _c, _l, _u, _tester, tested in readings:
                tested_moment = _moment(tested)
                if tested_moment is not None and tested_moment > entered:
                    errors.append(
                        f"reading ({substance}) was tested at {tested}, "
                        f"after the entered_at {values['entered_at']}; "
                        "the atmospheric test results on the permit are "
                        "tested before entry, so a test recorded after "
                        "the entrants went in does not clear this "
                        "entry — check the tested-at or the entry "
                        "time. Entry refused, nobody is recorded "
                        "inside."
                    )
        if permit is not None:
            # A reading is tested at the permit's site, so its
            # tested day binds to site life like the entry day:
            # a test from before the site opened (or after it
            # closed) cannot clear entrants into the space.
            for day in sorted({tested[:10] for *_rest, tested in readings}):
                site_error = self._confined_site_error(
                    conn, str(permit["site"]), day, "confined reading"
                )
                if site_error:
                    errors.append(site_error)
        if permit is not None and not reading_errors:
            duplicate_entry = self._duplicate_live_entry(
                conn,
                permit["id"],
                values,
                entrants,
                f.get("notes", "").strip(),
                readings,
            )
            if duplicate_entry:
                errors.append(duplicate_entry)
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
