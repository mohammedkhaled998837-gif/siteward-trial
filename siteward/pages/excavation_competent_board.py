"""Excavation competent board: daily inspections per competent person.

A view over the excavations register, not a second register.
29 CFR 1926.651(k)(1) requires daily inspections of excavations
by a competent person and (k)(2) requires exposed employees be
removed where the competent person finds evidence of a possible
cave-in or other hazardous condition (README, Excavations); no
inspection quota or safe-rate target is set, so none is assumed
here. The board is read at an as-of date the manager enters and
nothing is preselected. Per competent person as recorded it
shows live inspections by then (standing inspections on live
excavations) split safe to enter and hazard found, the safe
share in Decimal and undefined when there is no live
inspection, excavations and sites touched, and the latest live
inspection named. Withdrawn inspections, inspections on
withdrawn excavations, and inspections after the entered date
are counted apart in that precedence and enter no live count; a
competent person with no live inspection by then is named.
Recording, withdrawing, or restoring an inspection or an
excavation on the excavation screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Competent:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.safe = 0
        self.withdrawn = 0
        self.on_withdrawn_excavations = 0
        self.after = 0
        self.excavations: set[str] = set()
        self.sites: set[str] = set()
        self.latest_excavation = ""
        self.latest_result = ""
        self.latest_date = ""

    @property
    def hazard(self) -> int:
        return self.live - self.safe

    @property
    def share(self) -> str:
        return _share(self.safe, self.live)


class ExcavationCompetentBoardMixin(BoardCommonMixin):
    def _excavation_competent_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Competent]:
        people: dict[str, _Competent] = {}
        for row in conn.execute(
            "SELECT c.*, k.excavation_id AS excavation_code, "
            "k.withdrawn AS excavation_withdrawn, "
            "s.name AS site_name "
            "FROM excavation_inspections c "
            "JOIN excavations k ON k.id=c.excavation_pk "
            "JOIN sites s ON s.id=k.site_id "
            "ORDER BY c.inspected_date, c.id"
        ):
            name = str(row["competent_person"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Competent(name)
                people[identity_key(name)] = person
            inspected = str(row["inspected_date"])[:10]
            if asof is not None and inspected > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            if row["excavation_withdrawn"]:
                person.on_withdrawn_excavations += 1
                continue
            person.live += 1
            if str(row["result"]) == "safe_to_enter":
                person.safe += 1
            person.excavations.add(identity_key(str(row["excavation_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_excavation = str(row["excavation_code"])
            person.latest_result = str(row["result"])
            person.latest_date = inspected
        return list(people.values())

    def _excavation_competent_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Excavation competent board",
            href="/excavation-competent-board",
        )

    def excavation_competent_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._excavation_competent_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._excavation_competent_rows(conn, asof)
        live = sum(p.live for p in people)
        safe = sum(p.safe for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        on_withdrawn = sum(p.on_withdrawn_excavations for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Excavation competent board</h1>"
            "<p>Daily excavation inspections per competent person as recorded, "
            "from the <a href='/excavations'>excavations "
            "register</a>: live inspections by the date you enter, "
            "split safe to enter and hazard found, excavations "
            "and sites touched, and the latest live inspection. "
            "No inspection quota or safe-rate target is built "
            "in; the as-of date is yours to enter. Record, "
            "withdraw, or restore an inspection or an excavation "
            "on the excavation screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(safe, live)
        summary = (
            f"<div class='card'><b>competent people: {len(people)}</b>"
            f" · live inspections: {live}"
            f" · safe to enter: {safe}"
            f" · hazard found: {live - safe}"
            f" · withdrawn: {withdrawn}"
            f" · on withdrawn excavations: {on_withdrawn}"
            f" · after as-of: {after}"
            f" · safe share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "inspected by then; no date is assumed.</p>"
                + summary
                + form
                + self._excavation_competent_table(people, None)
            )
            return self.html("Excavation competent board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/excavation-competent-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._excavation_competent_table(people, asof)
        )
        return self.html("Excavation competent board", body)

    def _excavation_competent_table(
        self, people: list[_Competent], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.safe} safe to enter · "
                f"{person.hazard} hazard found · {person.withdrawn} withdrawn · "
                f"{person.on_withdrawn_excavations} on withdrawn excavations · "
                f"{person.after} after as-of · {len(person.excavations)} excavations · "
                f"{len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_excavation and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_excavation)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_excavation:
                latest = (
                    f"{esc(person.latest_excavation)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live inspection by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Competent person</th><th>Inspections</th>"
            "<th>Safe share</th><th>Latest live inspection</th></tr>"
            + rows
            + "</table>"
        )

    def excavation_competent_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._excavation_competent_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._excavation_competent_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "competent_person",
                "live_inspections",
                "safe_to_enter",
                "hazard_found",
                "withdrawn",
                "on_withdrawn_excavations",
                "after_asof",
                "safe_share",
                "excavations",
                "sites",
                "latest_excavation",
                "latest_result",
                "latest_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.safe,
                person.hazard,
                person.withdrawn,
                person.on_withdrawn_excavations,
                person.after,
                person.share,
                len(person.excavations),
                len(person.sites),
                person.latest_excavation,
                person.latest_result,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("excavation-competent-board.csv", out.getvalue())
