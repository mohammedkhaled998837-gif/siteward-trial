"""Fall checker board: fall-area readiness checks per checker.

A view over the fall protection register, not a second
register. 29 CFR 1926.501 requires fall protection where
employees work at height and 1926.502 sets the criteria for
the systems (README, Fall protection board); no check quota
or ready-rate target is set, so none is assumed here. The
board is read at an as-of date the manager enters and nothing
is preselected. Per checker as recorded it shows live checks
by then (standing checks on live areas) split ready and not
ready, the ready share in Decimal and undefined when there is
no live check, areas and sites touched, and the latest live
check named. Checks after the entered date, withdrawn checks,
and checks on withdrawn areas are counted apart in that
precedence and enter no live count; a checker with no live
check by then is named. Recording, withdrawing, or restoring
a check or an area on the fall protection screens moves the
board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _fall_checker_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _FallChecker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.ready = 0
        self.withdrawn = 0
        self.on_withdrawn_areas = 0
        self.after = 0
        self.areas: set[str] = set()
        self.sites: set[str] = set()
        self.latest_area = ""
        self.latest_result = ""
        self.latest_date = ""

    @property
    def not_ready(self) -> int:
        return self.live - self.ready

    @property
    def share(self) -> str:
        return _fall_checker_share(self.ready, self.live)


class FallCheckerBoardMixin(BoardCommonMixin):
    def _fall_checker_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_FallChecker]:
        people: dict[str, _FallChecker] = {}
        for row in conn.execute(
            "SELECT c.*, a.area_id AS area_code, "
            "a.withdrawn AS area_withdrawn, s.name AS site_name "
            "FROM fall_area_checks c "
            "JOIN fall_areas a ON a.id=c.area_pk "
            "JOIN sites s ON s.id=a.site_id "
            "ORDER BY c.checked_date, c.id"
        ):
            name = str(row["checked_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _FallChecker(name)
                people[identity_key(name)] = person
            checked = str(row["checked_date"])[:10]
            if asof is not None and checked > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            if row["area_withdrawn"]:
                person.on_withdrawn_areas += 1
                continue
            person.live += 1
            if str(row["result"]) == "ready":
                person.ready += 1
            person.areas.add(identity_key(str(row["area_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_area = str(row["area_code"])
            person.latest_result = str(row["result"])
            person.latest_date = checked
        return list(people.values())

    def _fall_checker_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Fall checker board",
            href="/fall-checker-board",
        )

    def fall_checker_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._fall_checker_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._fall_checker_rows(conn, asof)
        live = sum(p.live for p in people)
        ready = sum(p.ready for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        on_withdrawn = sum(p.on_withdrawn_areas for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Fall checker board</h1>"
            "<p>Fall-area readiness checks per checker as recorded, "
            "from the <a href='/fall-board'>fall protection "
            "register</a>: live checks by the date you enter, "
            "split ready and not ready, areas and sites "
            "touched, and the latest live check. No check quota "
            "or ready-rate target is built in; the as-of "
            "date is yours to enter. Record, withdraw, or "
            "restore a check or an area on the fall protection "
            "screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _fall_checker_share(ready, live)
        summary = (
            f"<div class='card'><b>checkers: {len(people)}</b>"
            f" · live checks: {live}"
            f" · ready: {ready}"
            f" · not ready: {live - ready}"
            f" · withdrawn: {withdrawn}"
            f" · on withdrawn areas: {on_withdrawn}"
            f" · after as-of: {after}"
            f" · ready share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "checked by then; no date is assumed.</p>"
                + summary
                + form
                + self._fall_checker_table(people, None)
            )
            return self.html("Fall checker board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/fall-checker-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._fall_checker_table(people, asof)
        )
        return self.html("Fall checker board", body)

    def _fall_checker_table(self, people: list[_FallChecker], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.ready} ready · "
                f"{person.not_ready} not ready · {person.withdrawn} withdrawn · "
                f"{person.on_withdrawn_areas} on withdrawn areas · "
                f"{person.after} after as-of · {len(person.areas)} areas · "
                f"{len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_area and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_area)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_area:
                latest = (
                    f"{esc(person.latest_area)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}"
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
            "<th>Ready share</th><th>Latest live check</th></tr>" + rows + "</table>"
        )

    def fall_checker_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._fall_checker_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._fall_checker_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "checker",
                "live_checks",
                "ready",
                "not_ready",
                "withdrawn",
                "on_withdrawn_areas",
                "after_asof",
                "ready_share",
                "areas",
                "sites",
                "latest_area",
                "latest_result",
                "latest_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.ready,
                person.not_ready,
                person.withdrawn,
                person.on_withdrawn_areas,
                person.after,
                person.share,
                len(person.areas),
                len(person.sites),
                person.latest_area,
                person.latest_result,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("fall-checker-board.csv", out.getvalue())
