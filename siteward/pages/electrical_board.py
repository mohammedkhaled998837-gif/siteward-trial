"""Electrical inspection board: panels, temporary supplies and
generators with the inspection interval the manager enters.

29 CFR 1926.20(b)(2) requires programs to provide for frequent
and regular inspections of job sites, materials and equipment
by designated competent persons
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20),
and 1926.405 covers electrical installations and the qualified
persons who work on them
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.405).
Neither sets a general re-inspection interval for distribution
panels, temporary supplies or generators, so each installation
carries the interval in days the manager enters, with its basis
and who decided it — never presented as an OSHA interval. A
failed inspection names the defect and the installation is
do-not-use until a later pass. GFCI / assured-grounding tests
(1926.404) and electrical work permits (1926.417) stay on their
own pages.
"""

from typing import cast

from .board_equipment_common import RANK as RANK
from .board_equipment_common import current_percent as current_percent
from .board_equipment_common import (
    equipment_last_text,
    equipment_sorted_board,
    equipment_summary,
    kind_options,
)
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    interval_days_value,
)
from .electrical_board_actions import (
    INSTALL_FIELDS,
    KINDS,
    ElectricalBoardActionsMixin,
)


class ElectricalBoardMixin(ElectricalBoardActionsMixin):
    def _electrical_installation(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT e.*, s.name AS site_name "
                "FROM electrical_installations e "
                "JOIN sites s ON s.id=e.site_id WHERE e.id=?",
                (pk,),
            ).fetchone(),
        )

    def _electrical_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT e.*, s.name AS site_name "
                "FROM electrical_installations e "
                "JOIN sites s ON s.id=e.site_id ORDER BY e.id"
            ).fetchall(),
        )

    def _electrical_latest(self, conn: Connection) -> dict[int, Row]:
        latest: dict[int, Row] = {}
        for row in conn.execute(
            "SELECT * FROM electrical_inspections WHERE withdrawn=0 "
            "ORDER BY inspected_date, id"
        ):
            latest[row["installation_id"]] = row
        return latest

    def electrical_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._electrical_create(conn, f)
        return self._electrical_page(conn, [])

    def _electrical_page(self, conn: Connection, errors: list[str]) -> Response:
        rows = self._electrical_rows(conn)
        latest = self._electrical_latest(conn)
        board = equipment_sorted_board(rows, latest, self.today_fn())
        summary = equipment_summary("Live electrical installations:", board)
        rows_html = ""
        for _rank, due, r, _key, label in board:
            last_text = equipment_last_text(latest, r)
            rows_html += (
                f"<tr><td><a href='/electrical-board/{r['id']}'>"
                f"{esc(r['installation_id'])}</a></td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(KINDS.get(r['kind'], r['kind']))}</td>"
                f"<td>{esc(r['location'])}</td>"
                f"<td>{esc(r['interval_days'])} days</td>"
                f"<td>{last_text}</td>"
                f"<td>{esc(due)}</td>"
                f"<td>{esc(label)}</td></tr>"
            )
        options = kind_options(KINDS)
        body = (
            "<h1>Electrical inspection board</h1>"
            "<p>Distribution panels, temporary supplies and "
            "generators, each with the inspection interval in "
            "days you enter and its basis. 29 CFR 1926.20(b)(2) "
            "requires frequent and regular inspections by "
            "competent persons and 1926.405 covers electrical "
            "installations; neither sets a general re-inspection "
            "interval here, so the interval is your site "
            "program's own. A failed inspection names the defect "
            "and the installation is do-not-use until a later "
            "pass.</p>"
            + (
                self.errors_block(errors) + "<p>nothing was stored.</p>"
                if errors
                else ""
            )
            + summary
            + "<p><a href='/electrical-board.csv'>Export CSV</a></p>"
            "<table><tr><th>ID</th><th>Site</th><th>Kind</th>"
            "<th>Location</th><th>Interval</th>"
            "<th>Last inspection</th><th>Next due</th>"
            "<th>Status</th></tr>" + rows_html + "</table>"
            "<form method='post' class='card'>"
            "<h2>New electrical installation</h2>"
            "<label>Installation ID</label><input name='installation_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            f"<label>Kind</label><select name='kind'>{options}</select>"
            "<label>Location</label><input name='location'>"
            "<label>Inspection interval (days, you enter it)</label>"
            "<input name='interval_days'>"
            "<label>Interval basis</label><input name='interval_basis'>"
            "<label>Decided by</label><input name='decided_by'>"
            "<label>In-service date</label><input name='in_service_date' "
            "placeholder='YYYY-MM-DD'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record installation</button></form>"
        )
        return self.html("Electrical inspection board", body)

    def _electrical_create(self, conn: Connection, f: Fields) -> Response:
        installation_id = f.get("installation_id", "").strip()
        site_id = f.get("site_id", "").strip()
        values = {k: f.get(k, "").strip() for k in INSTALL_FIELDS}
        errors = []
        if not installation_id:
            errors.append(
                "installation_id is empty; enter it — it is never filled in for you."
            )
        site = None
        if site_id.isdigit():
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            errors.append("site_id is not chosen; choose the site.")
        errors += self._electrical_install_errors(values)
        if site is not None and self.valid_date(values["in_service_date"]):
            problem = self.lifecycle_error(
                site, values["in_service_date"], "electrical installation"
            )
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn,
            "electrical_installations",
            "installation_id",
            installation_id,
            "Installation ID",
            "installation",
        )
        if duplicate:
            errors.append(duplicate)
        if site is not None and values["kind"] in KINDS and values["location"]:
            errors += self._electrical_duplicate_errors(conn, site["id"], values)
        if errors:
            return self._electrical_page(conn, errors)
        assert site is not None
        cur = conn.execute(
            "INSERT INTO electrical_installations(installation_id, "
            "site_id, kind, location, interval_days, interval_basis, "
            "decided_by, in_service_date, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                installation_id,
                site["id"],
                values["kind"],
                values["location"],
                interval_days_value(values["interval_days"]),
                values["interval_basis"],
                values["decided_by"],
                values["in_service_date"],
                values["notes"],
            ),
        )
        conn.commit()
        return self.redirect(f"/electrical-board/{cur.lastrowid}")
