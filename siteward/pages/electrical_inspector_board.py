"""Electrical inspector board: inspections per inspector.

A view over the electrical inspection register, not a second
register. 29 CFR 1926.20(b)(2) requires frequent and regular
inspections by designated competent persons and 1926.405
covers electrical installations (README, Electrical
inspection board); neither sets a per-inspector quota or
pass-rate target, so none is assumed here. The board is read
at an as-of date the manager enters and nothing is
preselected. Per inspector as recorded it shows live
inspections by then (standing inspections on live
installations) split pass and fail, the pass share in
Decimal and undefined when there is no live inspection,
installations and sites touched, and the latest live
inspection named. Inspections after the entered date,
withdrawn inspections, and inspections on withdrawn
installations are counted apart in that precedence and enter
no live count; an inspector with no live inspection by then
is named. Recording, withdrawing, or restoring an inspection
or an installation on the electrical screens moves the
board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _electrical_inspector_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _ElectricalInspector:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.passed = 0
        self.withdrawn = 0
        self.on_withdrawn_installations = 0
        self.after = 0
        self.installations: set[str] = set()
        self.sites: set[str] = set()
        self.latest_installation = ""
        self.latest_result = ""
        self.latest_date = ""

    @property
    def failed(self) -> int:
        return self.live - self.passed

    @property
    def share(self) -> str:
        return _electrical_inspector_share(self.passed, self.live)


class ElectricalInspectorBoardMixin(BoardCommonMixin):
    def _electrical_inspector_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_ElectricalInspector]:
        people: dict[str, _ElectricalInspector] = {}
        for row in conn.execute(
            "SELECT i.*, e.installation_id AS installation_code, "
            "e.withdrawn AS installation_withdrawn, "
            "s.name AS site_name "
            "FROM electrical_inspections i "
            "JOIN electrical_installations e "
            "ON e.id=i.installation_id "
            "JOIN sites s ON s.id=e.site_id "
            "ORDER BY i.inspected_date, i.id"
        ):
            name = str(row["inspector"])
            person = people.get(identity_key(name))
            if person is None:
                person = _ElectricalInspector(name)
                people[identity_key(name)] = person
            inspected = str(row["inspected_date"])[:10]
            if asof is not None and inspected > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            if row["installation_withdrawn"]:
                person.on_withdrawn_installations += 1
                continue
            person.live += 1
            if str(row["result"]) == "pass":
                person.passed += 1
            person.installations.add(identity_key(str(row["installation_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_installation = str(row["installation_code"])
            person.latest_result = str(row["result"])
            person.latest_date = inspected
        return list(people.values())

    def _electrical_inspector_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Electrical inspector board",
            href="/electrical-inspector-board",
        )

    def electrical_inspector_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._electrical_inspector_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._electrical_inspector_rows(conn, asof)
        live = sum(p.live for p in people)
        passed = sum(p.passed for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        on_withdrawn = sum(p.on_withdrawn_installations for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Electrical inspector board</h1>"
            "<p>Electrical inspections per inspector as recorded, "
            "from the <a href='/electrical-board'>electrical "
            "inspection register</a>: live inspections by the "
            "date you enter, split pass and fail, installations "
            "and sites touched, and the latest live inspection. "
            "No inspection quota or pass-rate target is built "
            "in; the as-of date is yours to enter. Record, "
            "withdraw, or restore an inspection or an "
            "installation on the electrical screens and the "
            "board moves.</p>"
        )
        share = (
            "undefined" if asof is None else _electrical_inspector_share(passed, live)
        )
        summary = (
            f"<div class='card'><b>inspectors: {len(people)}</b>"
            f" · live inspections: {live}"
            f" · pass: {passed}"
            f" · fail: {live - passed}"
            f" · withdrawn: {withdrawn}"
            f" · on withdrawn installations: {on_withdrawn}"
            f" · after as-of: {after}"
            f" · pass share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "inspected by then; no date is assumed.</p>"
                + summary
                + form
                + self._electrical_inspector_table(people, None)
            )
            return self.html("Electrical inspector board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/electrical-inspector-board.csv?asof="
            + f"{quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._electrical_inspector_table(people, asof)
        )
        return self.html("Electrical inspector board", body)

    def _electrical_inspector_table(
        self, people: list[_ElectricalInspector], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.passed} pass · "
                f"{person.failed} fail · {person.withdrawn} withdrawn · "
                f"{person.on_withdrawn_installations} on withdrawn "
                f"installations · {person.after} after as-of · "
                f"{len(person.installations)} installations · "
                f"{len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_installation and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_installation)} "
                    f"{esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_installation:
                latest = (
                    f"{esc(person.latest_installation)} "
                    f"{esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live inspection by then"
            rows += (
                "<tr><td>"
                f"{esc(person.name) if person.name else 'not recorded'}"
                "</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Inspector</th><th>Inspections</th>"
            "<th>Pass share</th><th>Latest live inspection</th></tr>"
            + rows
            + "</table>"
        )

    def electrical_inspector_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._electrical_inspector_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._electrical_inspector_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "inspector",
                "live_inspections",
                "pass",
                "fail",
                "withdrawn",
                "on_withdrawn_installations",
                "after_asof",
                "pass_share",
                "installations",
                "sites",
                "latest_installation",
                "latest_result",
                "latest_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.passed,
                person.failed,
                person.withdrawn,
                person.on_withdrawn_installations,
                person.after,
                person.share,
                len(person.installations),
                len(person.sites),
                person.latest_installation,
                person.latest_result,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("electrical-inspector-board.csv", out.getvalue())
