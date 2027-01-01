"""Heat-plan checker board: plan checks per checker as recorded.

A view over the heat-plan check register, not a second register.
OSHA's heat guidance is water, rest and shade
(https://www.osha.gov/heat-exposure/water-rest-shade) — guidance,
not a federal heat standard: no federal heat standard sets a
water quantity, a shade area or a rest interval here, so each
check already records readiness against the manager's own site
heat plan (README, Heat-plan checks) and no checking quota or
all-ready target is assumed. The board is read at an as-of date
the manager enters and nothing is preselected. Per checker as
recorded it shows live checks by then split all-ready and with
gaps, the gap count per element, the all-ready share in Decimal
and undefined when there is no live check, sites and shifts
covered, and the latest live check named with its gaps.
Withdrawn checks and checks after the entered date are counted
apart in that precedence and enter no live count; a checker with
no live check by then is named. Recording, correcting,
withdrawing, or restoring a check on the heat-plan screens moves
the board.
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
from .heat_plan_actions import ELEMENTS, gaps


class _Checker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.all_ready = 0
        self.withdrawn = 0
        self.after = 0
        self.gap_counts: dict[str, int] = {element: 0 for element in ELEMENTS}
        self.sites: set[str] = set()
        self.shifts: set[str] = set()
        self.latest_check = ""
        self.latest_date = ""
        self.latest_shift = ""
        self.latest_gaps: list[str] = []

    @property
    def with_gaps(self) -> int:
        return self.live - self.all_ready

    @property
    def share(self) -> str:
        return _share(self.all_ready, self.live)


class HeatPlanCheckerBoardMixin(BoardCommonMixin):
    def _heat_plan_checker_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Checker]:
        people: dict[str, _Checker] = {}
        for row in conn.execute(
            "SELECT h.*, s.name AS site_name "
            "FROM heat_plan_checks h "
            "JOIN sites s ON s.id=h.site_id "
            "ORDER BY h.check_date, h.id"
        ):
            name = str(row["checked_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Checker(name)
                people[identity_key(name)] = person
            checked = str(row["check_date"])[:10]
            if asof is not None and checked > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            missing = gaps(row)
            if not missing:
                person.all_ready += 1
            for element in missing:
                person.gap_counts[element] += 1
            person.sites.add(identity_key(str(row["site_name"])))
            person.shifts.add(identity_key(str(row["shift"])))
            person.latest_check = str(row["check_id"])
            person.latest_date = checked
            person.latest_shift = str(row["shift"])
            person.latest_gaps = missing
        return list(people.values())

    def _heat_plan_checker_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Heat-plan checker board",
            href="/heat-plan-checker-board",
        )

    def heat_plan_checker_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._heat_plan_checker_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._heat_plan_checker_rows(conn, asof)
        live = sum(p.live for p in people)
        all_ready = sum(p.all_ready for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        gap_counts = {
            element: sum(p.gap_counts[element] for p in people) for element in ELEMENTS
        }
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Heat-plan checker board</h1>"
            "<p>Heat-plan checks per checker as recorded, "
            "from the <a href='/heat-plan'>heat-plan checks "
            "register</a>: live checks by the date you enter, "
            "split all-ready and with gaps, the gap count per "
            "element, sites and shifts covered, and the latest "
            "live check. Readiness is against your own site heat "
            "plan; no checking quota or all-ready target is "
            "built in and the as-of date is yours to enter. "
            "Record, correct, withdraw, or restore a check on "
            "the heat-plan screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(all_ready, live)
        summary = (
            f"<div class='card'><b>checkers: {len(people)}</b>"
            f" · live checks: {live}"
            f" · all-ready: {all_ready}"
            f" · with gaps: {live - all_ready}"
            + "".join(
                f" · {element} gaps: {gap_counts[element]}" for element in ELEMENTS
            )
            + f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · all-ready share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "checked by then; no date is assumed.</p>"
                + summary
                + form
                + self._heat_plan_checker_table(people, None)
            )
            return self.html("Heat-plan checker board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/heat-plan-checker-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._heat_plan_checker_table(people, asof)
        )
        return self.html("Heat-plan checker board", body)

    def _heat_plan_checker_table(
        self, people: list[_Checker], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.all_ready} all-ready · "
                f"{person.with_gaps} with gaps · "
                + " · ".join(
                    f"{element} gaps {person.gap_counts[element]}"
                    for element in ELEMENTS
                )
                + f" · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.sites)} sites · "
                f"{len(person.shifts)} shifts"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_check and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                gap_text = (
                    "all-ready"
                    if not person.latest_gaps
                    else "gaps: " + ", ".join(person.latest_gaps)
                )
                latest = (
                    f"{esc(person.latest_check)} on {esc(person.latest_date)} "
                    f"{esc(person.latest_shift)}, {esc(gap_text)}, "
                    f"{days} days before"
                )
            elif person.latest_check:
                latest = (
                    f"{esc(person.latest_check)} on {esc(person.latest_date)} "
                    f"{esc(person.latest_shift)}"
                )
            else:
                latest = "no live check by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Checker</th><th>Checks</th>"
            "<th>All-ready share</th><th>Latest live check</th></tr>"
            + rows
            + "</table>"
        )

    def heat_plan_checker_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._heat_plan_checker_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._heat_plan_checker_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "checker",
                "live_checks",
                "all_ready",
                "with_gaps",
                *[f"{element}_gaps" for element in ELEMENTS],
                "withdrawn",
                "after_asof",
                "all_ready_share",
                "sites",
                "shifts",
                "latest_check",
                "latest_date",
                "latest_shift",
                "latest_gaps",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.all_ready,
                person.with_gaps,
                *[person.gap_counts[element] for element in ELEMENTS],
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.shifts),
                person.latest_check,
                person.latest_date,
                person.latest_shift,
                ", ".join(person.latest_gaps),
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("heat-plan-checker-board.csv", out.getvalue())
