"""Returner board: returned inspection rounds per returner.

A view over the inspection rounds register, not a second
register. 29 CFR 1926.20(b)(2) requires programs to provide
for frequent and regular inspections of the job sites,
materials, and equipment to be made by competent persons
designated by the employers (README, Inspection plan); that
text sets no return or rework deadline and no returner quota,
so none is assumed here. The board is read at an as-of date
the manager enters and nothing is preselected. Per returner
as recorded it shows live returns (returned by then and not
withdrawn) split still returned / superseded by a resubmitted
version, the still-returned share in Decimal and undefined
when there is no live return, sites, areas and submitters
touched, the latest live return named, and the oldest still
returned round named with its waiting days. Withdrawn returns
and returns after the entered date are counted apart and
enter no live count; a returner with no live return by then
is named. Returning, recalling a return, resubmitting, or
withdrawing a round on the inspections screens moves the
board.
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


class _Returner:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.still = 0
        self.superseded = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.areas: set[str] = set()
        self.submitters: set[str] = set()
        self.latest_area = ""
        self.latest_site = ""
        self.latest_date = ""
        self.oldest_still_area = ""
        self.oldest_still_date = ""

    @property
    def share(self) -> str:
        return _share(self.still, self.live)


class ReturnerBoardMixin(BoardCommonMixin):
    def _returner_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Returner]:
        people: dict[str, _Returner] = {}
        for row in conn.execute(
            "SELECT i.*, s.name AS site_name FROM inspections i "
            "JOIN sites s ON s.id=i.site_id "
            "WHERE i.returned_by <> '' "
            "ORDER BY i.returned_date, i.id"
        ):
            name = str(row["returned_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Returner(name)
                people[identity_key(name)] = person
            returned = str(row["returned_date"])[:10]
            if asof is not None and returned > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            if str(row["review_status"]) == "superseded":
                person.superseded += 1
            else:
                person.still += 1
                if not person.oldest_still_date:
                    person.oldest_still_area = str(row["area"])
                    person.oldest_still_date = returned
            person.sites.add(identity_key(str(row["site_name"])))
            person.areas.add(identity_key(str(row["area"])))
            person.submitters.add(identity_key(str(row["submitted_by"])))
            person.latest_area = str(row["area"])
            person.latest_site = str(row["site_name"])
            person.latest_date = returned
        return list(people.values())

    def _returner_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Returner board",
            href="/returner-board",
        )

    def returner_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._returner_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._returner_board_rows(conn, asof)
        live = sum(p.live for p in people)
        still = sum(p.still for p in people)
        superseded = sum(p.superseded for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Returner board</h1>"
            "<p>Returned inspection rounds per returner as "
            "recorded, from the <a href='/inspections'>inspections "
            "register</a>: live returns by the date you enter "
            "split still returned and superseded by a "
            "resubmitted version, sites, areas and submitters "
            "touched, the latest live return, and the oldest "
            "still returned round. No return or rework deadline "
            "or returner quota is built in; the as-of date is "
            "yours to enter. Return, recall a return, resubmit, "
            "or withdraw a round on the inspections screens and "
            "the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(still, live)
        summary = (
            f"<div class='card'><b>returners: {len(people)}</b>"
            f" · live returns: {live}"
            f" · still returned: {still}"
            f" · superseded: {superseded}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · still-returned share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "returned a round by then; no date is assumed.</p>"
                + summary
                + form
                + self._returner_board_table(people, None)
            )
            return self.html("Returner board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/returner-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._returner_board_table(people, asof)
        )
        return self.html("Returner board", body)

    def _returner_board_table(self, people: list[_Returner], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live returns · "
                f"{person.still} still returned · "
                f"{person.superseded} superseded · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · "
                f"{len(person.sites)} sites · {len(person.areas)} areas · "
                f"{len(person.submitters)} submitters"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_date and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_area)} at {esc(person.latest_site)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_date:
                latest = (
                    f"{esc(person.latest_area)} at {esc(person.latest_site)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live return by then"
            if person.oldest_still_date and asof is not None:
                waiting = (asof - date.fromisoformat(person.oldest_still_date)).days
                latest += (
                    f"; oldest still returned {esc(person.oldest_still_area)} "
                    f"since {esc(person.oldest_still_date)}, "
                    f"waiting {waiting} days"
                )
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Returner</th><th>Returns</th>"
            "<th>Still-returned share</th><th>Latest live return</th></tr>"
            + rows
            + "</table>"
        )

    def returner_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._returner_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._returner_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "returner",
                "live_returns",
                "still_returned",
                "superseded",
                "withdrawn",
                "after_asof",
                "still_returned_share",
                "sites",
                "areas",
                "submitters",
                "latest_area",
                "latest_site",
                "latest_date",
                "oldest_still_area",
                "oldest_still_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.still,
                person.superseded,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.areas),
                len(person.submitters),
                person.latest_area,
                person.latest_site,
                person.latest_date,
                person.oldest_still_area,
                person.oldest_still_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("returner-board.csv", out.getvalue())
