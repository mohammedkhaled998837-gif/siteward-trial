"""Tool inspection board: hand and power tools with the
inspection interval the manager enters.

29 CFR 1926.300(a) requires all hand and power tools to be
maintained in a safe condition
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.300),
1926.300(b)(1) requires power-operated tools designed to
accommodate guards to be equipped with them when in use, and
1926.301(a) forbids issuing or permitting unsafe hand tools
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.301).
None of these sets a re-inspection interval in days, so each tool
carries the interval the manager enters, with its basis and who
decided it — never presented as an OSHA interval. A failed
inspection names the defect and the tool is do-not-use until a
later pass; a pass with a missing guard is refused by name.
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
from .tool_board_actions import KINDS, TOOL_FIELDS, ToolBoardActionsMixin


class ToolBoardMixin(ToolBoardActionsMixin):
    def _tool(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT t.*, s.name AS site_name FROM tools t "
                "JOIN sites s ON s.id=t.site_id WHERE t.id=?",
                (pk,),
            ).fetchone(),
        )

    def _tool_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT t.*, s.name AS site_name FROM tools t "
                "JOIN sites s ON s.id=t.site_id ORDER BY t.id"
            ).fetchall(),
        )

    def _tool_latest(self, conn: Connection) -> dict[int, Row]:
        latest: dict[int, Row] = {}
        for row in conn.execute(
            "SELECT * FROM tool_inspections WHERE withdrawn=0 "
            "ORDER BY inspected_date, id"
        ):
            latest[row["tool_pk"]] = row
        return latest

    def tool_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._tool_create(conn, f)
        return self._tool_page(conn, [])

    def _tool_page(self, conn: Connection, errors: list[str]) -> Response:
        rows = self._tool_rows(conn)
        latest = self._tool_latest(conn)
        board = equipment_sorted_board(rows, latest, self.today_fn())
        summary = equipment_summary("Live tools:", board)
        rows_html = ""
        for _rank, due, r, _key, label in board:
            last_text = equipment_last_text(latest, r)
            rows_html += (
                f"<tr><td><a href='/tool-board/{r['id']}'>"
                f"{esc(r['tool_id'])}</a></td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(KINDS.get(r['kind'], r['kind']))}</td>"
                f"<td>{esc(r['name'])}</td>"
                f"<td>{esc(r['serial'])}</td>"
                f"<td>{esc(r['location'])}</td>"
                f"<td>{esc(r['interval_days'])} days</td>"
                f"<td>{last_text}</td>"
                f"<td>{esc(due)}</td>"
                f"<td>{esc(label)}</td></tr>"
            )
        options = kind_options(KINDS)
        body = (
            "<h1>Tool inspection board</h1>"
            "<p>Hand and power tools, each with the inspection "
            "interval in days you enter and its basis. 29 CFR "
            "1926.300(a) requires tools to be maintained in a safe "
            "condition, 1926.300(b)(1) requires guards on "
            "power-operated tools designed to accommodate them, "
            "and 1926.301(a) forbids issuing unsafe hand tools; "
            "none sets a re-inspection interval here, so the "
            "interval is your site program's own. A failed "
            "inspection names the defect and the tool is "
            "do-not-use until a later pass.</p>"
            + (
                self.errors_block(errors) + "<p>nothing was stored.</p>"
                if errors
                else ""
            )
            + summary
            + "<p><a href='/tool-board.csv'>Export CSV</a></p>"
            "<table><tr><th>ID</th><th>Site</th><th>Kind</th>"
            "<th>Tool</th><th>Serial</th><th>Location</th>"
            "<th>Interval</th><th>Last inspection</th>"
            "<th>Next due</th><th>Status</th></tr>" + rows_html + "</table>"
            "<form method='post' class='card'>"
            "<h2>New tool</h2>"
            "<label>Tool ID</label><input name='tool_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            f"<label>Kind</label><select name='kind'>{options}</select>"
            "<label>Tool name</label><input name='name'>"
            "<label>Serial / asset mark</label><input name='serial'>"
            "<label>Location</label><input name='location'>"
            "<label>Inspection interval (days, you enter it)</label>"
            "<input name='interval_days'>"
            "<label>Interval basis</label><input name='interval_basis'>"
            "<label>Decided by</label><input name='decided_by'>"
            "<label>In-service date</label><input name='in_service_date' "
            "placeholder='YYYY-MM-DD'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record tool</button></form>"
        )
        return self.html("Tool inspection board", body)

    def _tool_create(self, conn: Connection, f: Fields) -> Response:
        tool_id = f.get("tool_id", "").strip()
        site_id = f.get("site_id", "").strip()
        values = {k: f.get(k, "").strip() for k in TOOL_FIELDS}
        errors = []
        if not tool_id:
            errors.append("tool_id is empty; enter it — it is never filled in for you.")
        site = None
        if site_id.isdigit():
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            errors.append("site_id is not chosen; choose the site.")
        errors += self._tool_field_errors(values)
        if site is not None and self.valid_date(values["in_service_date"]):
            problem = self.lifecycle_error(site, values["in_service_date"], "tool")
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "tools", "tool_id", tool_id, "Tool ID", "tool"
        )
        if duplicate:
            errors.append(duplicate)
        errors += self._tool_serial_errors(conn, values["serial"])
        if errors:
            return self._tool_page(conn, errors)
        assert site is not None
        cur = conn.execute(
            "INSERT INTO tools(tool_id, site_id, kind, name, serial, "
            "location, interval_days, interval_basis, decided_by, "
            "in_service_date, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                tool_id,
                site["id"],
                values["kind"],
                values["name"],
                values["serial"],
                values["location"],
                interval_days_value(values["interval_days"]),
                values["interval_basis"],
                values["decided_by"],
                values["in_service_date"],
                values["notes"],
            ),
        )
        conn.commit()
        return self.redirect(f"/tool-board/{cur.lastrowid}")
