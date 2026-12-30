"""Lockout/tagout register: equipment, energy source as entered
by the user, lock/tag applied and released by whom and when,
still-locked list with age, export.

Construction source: 29 CFR 1926.417 requires controls to be
deactivated during work to be tagged, deenergized equipment or
circuits to be rendered inoperative with tags at all points
where they can be energized, and tags to identify plainly the
equipment or circuits being worked on
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.417).
29 CFR 1910.147 is the general-industry control of hazardous
energy standard for servicing and maintenance, defining the
authorized employee who locks or tags out equipment
(https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.147);
it is cited for that definition, not as a construction rule.
Neither sets a register form or a lock duration, so this
register invents none: the energy source, isolation point,
device kind and every time are entered for each entry, nothing
is preselected, and how long a lock has been on is computed at
an as-of moment the manager enters, never from a hidden clock.
The same lock/tag ID twice, or the same person with a second
live lock on the same equipment, energy source and isolation
point, is refused by name so one lock is never counted twice;
different people may each lock the same equipment.
"""

from datetime import datetime
from typing import cast

from .common import Connection, Fields, Files, Response, Row, esc, recorded_site
from .loto_actions import _FMT, LotoActionsMixin, _moment, _status

_KINDS = ("lock", "tag", "lock and tag")


class LotoMixin(LotoActionsMixin):
    def _loto_entry(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT e.*, s.name AS site_name FROM loto_entries e "
                "JOIN sites s ON s.id=e.site_id WHERE e.id=?",
                (pk,),
            ).fetchone(),
        )

    def _loto_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT e.*, s.name AS site_name FROM loto_entries e "
                "JOIN sites s ON s.id=e.site_id "
                "ORDER BY e.applied_at DESC, e.id DESC"
            ).fetchall(),
        )

    @staticmethod
    def _locked_at(entry: Row, as_of: datetime) -> bool:
        if entry["withdrawn"]:
            return False
        applied = _moment(entry["applied_at"])
        if applied is None or applied > as_of:
            return False
        if not entry["released_at"]:
            return True
        released = _moment(entry["released_at"])
        return released is not None and released > as_of

    def _loto_counts(
        self, conn: Connection, as_of: datetime
    ) -> tuple[list[tuple[Row, int]], int]:
        rows = self._loto_rows(conn)
        still = []
        for r in rows:
            if self._locked_at(r, as_of):
                applied = _moment(r["applied_at"])
                age = int((as_of - applied).total_seconds() // 60) if applied else 0
                still.append((r, age))
        released = sum(
            1
            for r in rows
            if not r["withdrawn"]
            and r["released_at"]
            and (_moment(r["released_at"]) or as_of) <= as_of
            and (_moment(r["applied_at"]) or as_of) <= as_of
        )
        return still, released

    # -- list + create + still-locked check -----------------------------
    def loto(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST" and f.get("form") == "check":
            return self._loto_check(conn, f)
        if method == "POST":
            return self._loto_create(conn, f)
        return self._loto_page(conn, None)

    def _loto_check(self, conn: Connection, f: Fields) -> Response:
        as_of_text = f.get("as_of", "").strip()
        as_of = _moment(as_of_text)
        if as_of is None:
            return self.html(
                "Lockout/tagout",
                self.errors_block(
                    [
                        (
                            f"as_of '{as_of_text}' is not a valid "
                            "YYYY-MM-DD HH:MM moment; enter the moment "
                            "to check what is still locked."
                        )
                    ]
                )
                + "<p><a href='/loto'>Lockout/tagout</a></p>",
            )
        return self._loto_page(conn, as_of)

    def _loto_page(self, conn: Connection, as_of: datetime | None) -> Response:
        rows = self._loto_rows(conn)
        if as_of is None:
            still_count = sum(1 for r in rows if _status(r) == "still locked")
            released = sum(1 for r in rows if _status(r) == "released")
            summary = (
                f"<div class='card'><b>Still locked (not released):</b> "
                f"{still_count} · released: {released}. Enter a moment "
                "below to list what is still locked then, with ages.</div>"
            )
            still_html = ""
        else:
            still, released = self._loto_counts(conn, as_of)
            summary = (
                f"<div class='card'><b>As of {as_of.strftime(_FMT)}:</b> "
                f"still locked: {len(still)} · released: {released}</div>"
            )
            still_html = "<h2>Still locked</h2>"
            if still:
                still_html += (
                    "<table><tr><th>Lock/tag</th><th>Equipment</th>"
                    "<th>Site</th><th>Energy source</th>"
                    "<th>Isolation point</th><th>Applied by</th>"
                    "<th>Applied at</th><th>Age</th></tr>"
                )
                for r, minutes in still:
                    still_html += (
                        f"<tr><td><a href='/loto/{r['id']}'>"
                        f"{esc(r['lock_id'])}</a></td>"
                        f"<td>{esc(r['equipment'])}</td>"
                        f"<td>{esc(r['site_name'])}</td>"
                        f"<td>{esc(r['energy_source'])}</td>"
                        f"<td>{esc(r['isolation_point'])}</td>"
                        f"<td>{esc(r['applied_by'])}</td>"
                        f"<td>{esc(r['applied_at'])}</td>"
                        f"<td><b>{minutes} minutes</b></td></tr>"
                    )
                still_html += "</table>"
            else:
                still_html += "<p>Nothing is still locked at that moment.</p>"
        rows_html = ""
        for r in rows:
            rows_html += (
                f"<tr><td><a href='/loto/{r['id']}'>{esc(r['lock_id'])}</a></td>"
                f"<td>{esc(r['equipment'])}</td><td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['energy_source'])}</td>"
                f"<td>{esc(r['isolation_point'])}</td>"
                f"<td>{esc(r['device_kind'])}</td>"
                f"<td>{esc(r['applied_by'])}</td>"
                f"<td>{esc(r['applied_at'])}</td>"
                f"<td>{esc(r['released_at'])}</td>"
                f"<td>{esc(r['released_by'])}</td>"
                f"<td>{_status(r)}</td></tr>"
            )
        kind_options = "".join(f"<option value='{k}'>{k}</option>" for k in _KINDS)
        body = (
            "<h1>Lockout/tagout register</h1>"
            "<p>Each lock or tag on equipment: the energy source and "
            "isolation point as you enter them, who applied it and "
            "when, and who released it and when. No lock duration "
            "is assumed; enter a moment to see what is still "
            "locked and how long each lock has been on.</p>"
            + summary
            + still_html
            + "<form method='post' class='card'><h2>Still-locked check</h2>"
            "<input type='hidden' name='form' value='check'>"
            "<label>As of (YYYY-MM-DD HH:MM)</label><input name='as_of'>"
            "<button>List still locked</button></form>"
            "<p><a href='/loto.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Record lock/tag</h2>"
            "<label>Lock/tag ID</label><input name='lock_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Equipment</label><input name='equipment'>"
            "<label>Energy source (as entered)</label>"
            "<input name='energy_source'>"
            "<label>Isolation point</label><input name='isolation_point'>"
            "<label>Device</label><select name='device_kind'>"
            "<option value=''>— choose —</option>" + kind_options + "</select>"
            "<label>Applied by (authorized employee)</label>"
            "<input name='applied_by'>"
            "<label>Applied at (YYYY-MM-DD HH:MM)</label>"
            "<input name='applied_at'>"
            "<label>Work task</label><input name='work_task'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record lock/tag</button></form>"
            "<table><tr><th>Lock/tag</th><th>Equipment</th><th>Site</th>"
            "<th>Energy source</th><th>Isolation point</th><th>Device</th>"
            "<th>Applied by</th><th>Applied at</th><th>Released at</th>"
            "<th>Released by</th><th>Status</th></tr>" + rows_html + "</table>"
        )
        return self.html("Lockout/tagout register", body)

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
        return cast(
            Row | None,
            conn.execute(
                "SELECT * FROM loto_entries WHERE site_id=? "
                "AND lower(equipment)=lower(?) "
                "AND lower(energy_source)=lower(?) "
                "AND lower(isolation_point)=lower(?) "
                "AND lower(applied_by)=lower(?) "
                "AND withdrawn=0 AND released_at='' AND id<>?",
                (
                    site_id,
                    equipment,
                    energy_source,
                    isolation_point,
                    applied_by,
                    exclude_pk,
                ),
            ).fetchone(),
        )

    def _loto_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "lock_id",
            "site_id",
            "equipment",
            "energy_source",
            "isolation_point",
            "device_kind",
            "applied_by",
            "applied_at",
            "work_task",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "lock_id",
                "site_id",
                "equipment",
                "energy_source",
                "isolation_point",
                "applied_by",
                "applied_at",
                "work_task",
            )
            if not values[k]
        ]
        if values["device_kind"] not in _KINDS:
            errors.append(
                f"device_kind '{values['device_kind']}' is not chosen; "
                "choose lock, tag, or lock and tag — the device is "
                "never assumed."
            )
        applied = _moment(values["applied_at"]) if values["applied_at"] else None
        if values["applied_at"] and applied is None:
            errors.append(
                f"applied_at '{values['applied_at']}' is not a valid "
                "YYYY-MM-DD HH:MM moment."
            )
        if applied is not None:
            future = self.future_event_date_error(
                values["applied_at"][:10], "applied_at"
            )
            if future:
                errors.append(future)
        site: Row | None = None
        if values["site_id"]:
            site, site_problem = recorded_site(conn, values["site_id"])
            if site_problem:
                errors.append(site_problem)
        if site is not None and applied is not None:
            problem = self.lifecycle_error(
                site, values["applied_at"][:10], "lockout/tagout entry"
            )
            if problem:
                errors.append(problem)
        if values["lock_id"]:
            existing = conn.execute(
                "SELECT lock_id FROM loto_entries WHERE lower(lock_id)=lower(?)",
                (values["lock_id"],),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"Lock/tag ID '{existing['lock_id']}' is already "
                    "recorded; the same lock is not recorded twice."
                )
        if site is not None and values["equipment"] and values["applied_by"]:
            present = self._already_locked(
                conn,
                str(site["id"]),
                values["equipment"],
                values["energy_source"],
                values["isolation_point"],
                values["applied_by"],
            )
            if present is not None:
                errors.append(
                    f"{present['applied_by']} already locked "
                    f"{present['equipment']} ({present['energy_source']}) "
                    f"at {present['isolation_point']} under "
                    f"{present['lock_id']} since {present['applied_at']}; "
                    "release that lock first — one lock is not "
                    "counted twice."
                )
        if errors:
            return self.html(
                "Lockout/tagout register",
                self.errors_block(errors) + "<p><a href='/loto'>Lockout/tagout</a></p>",
            )
        assert site is not None  # the errors return above covers no site
        cur = conn.execute(
            "INSERT INTO loto_entries(lock_id, site_id, equipment, "
            "energy_source, isolation_point, device_kind, applied_by, "
            "applied_at, work_task, notes) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                values["lock_id"],
                # The recorded site's own id, not int() on the
                # written text: the lookup above already named
                # this site for written forms like "01" or "1.0"
                # that int() cannot read.
                site["id"],
                values["equipment"],
                values["energy_source"],
                values["isolation_point"],
                values["device_kind"],
                values["applied_by"],
                values["applied_at"],
                values["work_task"],
                values["notes"],
            ),
        )
        return self.redirect(f"/loto/{cur.lastrowid}")
