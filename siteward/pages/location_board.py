"""Location board: observations per location at a date.

A view over the existing inspection observation register, not a
second register. 29 CFR 1926.20(b)(2) requires the employer's
program to provide for frequent and regular inspections of the
job sites, materials, and equipment by designated competent
persons (README, Inspection plan,
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20);
it prescribes no observation quota, closure target, or location
quota, so none is assumed and each location is read as
recorded, a blank one shown as not recorded and never merged
into a place. The board is read at an as-of date the manager
enters and nothing is preselected. Per location it shows live
observations observed by then, open and closed, the closed
share in Decimal and undefined when none live, the sites,
observers, and severity labels touched, the oldest open
observation with its age, and the latest live observation.
Withdrawn observations and ones observed after the entered
date count apart and enter no live count. Recording, closing,
reopening, or withdrawing an observation on the inspection
screens moves the board.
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


class _Location:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.open = 0
        self.closed = 0
        self.sites: set[int] = set()
        self.observers: set[str] = set()
        self.severities: set[str] = set()
        self.oldest = ""
        self.oldest_since = ""
        self.oldest_days = -1
        self.latest = ""
        self.latest_on = ""
        self.latest_days = -1

    @property
    def closed_share(self) -> str:
        return _share(self.closed, self.live)


class LocationBoardMixin(BoardCommonMixin):
    def _location_board_rows(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Location], int, int]:
        locations: dict[str, _Location] = {}
        withdrawn = 0
        after = 0
        for row in conn.execute(
            "SELECT * FROM observations ORDER BY observed_date, id"
        ):
            name = str(row["location"] or "")
            key = identity_key(name)
            entry = locations.get(key)
            if entry is None:
                entry = _Location(name)
                locations[key] = entry
            if int(row["withdrawn"]):
                withdrawn += 1
                continue
            observed = str(row["observed_date"])
            if asof is not None and observed > asof.isoformat():
                after += 1
                continue
            entry.live += 1
            entry.sites.add(int(row["site_id"]))
            entry.observers.add(identity_key(str(row["observer"] or "")))
            entry.severities.add(identity_key(str(row["severity"] or "")))
            if asof is not None:
                entry.latest = str(row["description"])
                entry.latest_on = observed
                entry.latest_days = (asof - date.fromisoformat(observed)).days
            if str(row["status"]) == "closed":
                entry.closed += 1
                continue
            entry.open += 1
            if asof is not None:
                days = (asof - date.fromisoformat(observed)).days
                if days > entry.oldest_days:
                    entry.oldest_days = days
                    entry.oldest = str(row["description"])
                    entry.oldest_since = observed
        return list(locations.values()), withdrawn, after

    def _location_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Location board",
            href="/location-board",
        )

    def location_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._location_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        locations, withdrawn, after = self._location_board_rows(conn, asof)
        live = sum(entry.live for entry in locations)
        open_count = sum(entry.open for entry in locations)
        closed = sum(entry.closed for entry in locations)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Location board</h1>"
            "<p>Inspection observations per location as recorded, "
            "from the <a href='/inspections'>inspection rounds</a>: "
            "live observations observed by the date you enter, open "
            "and closed, sites, observers, and severity labels "
            "touched, the oldest open observation, and the latest "
            "live one. A blank location is named not recorded "
            "and never merged into a place. No observation quota, "
            "closure target, or location quota is built in; the "
            "as-of date is yours to enter. Record, close, reopen, "
            "or withdraw an observation on the inspection screens "
            "and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(closed, live)
        summary = (
            f"<div class='card'><b>locations: {len(locations)}</b>"
            f" · live: {live}"
            f" · open: {open_count}"
            f" · closed: {closed}"
            f" · closed share: {share}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read each "
                "location then; no date is assumed.</p>"
                + summary
                + form
                + self._location_board_table(locations, None)
            )
            return self.html("Location board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/location-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._location_board_table(locations, asof)
        )
        return self.html("Location board", body)

    def _location_board_table(
        self, locations: list[_Location], asof: date | None
    ) -> str:
        rows = ""
        for entry in locations:
            if entry.live == 0:
                state = "none by then"
            elif entry.open:
                state = "open remaining"
            else:
                state = "all closed"
            counts = (
                f"{entry.live} live · {entry.open} open · "
                f"{entry.closed} closed · {len(entry.sites)} sites · "
                f"{len(entry.observers)} observers · "
                f"{len(entry.severities)} severities"
            )
            share = "undefined" if asof is None else entry.closed_share
            oldest = ""
            if entry.oldest and asof is not None:
                oldest = (
                    f"{esc(entry.oldest)} since "
                    f"{esc(entry.oldest_since)}, "
                    f"{entry.oldest_days} days"
                )
            latest = ""
            if entry.latest and asof is not None:
                latest = (
                    f"{esc(entry.latest)} on "
                    f"{esc(entry.latest_on)}, "
                    f"{entry.latest_days} days before"
                )
            rows += (
                f"<tr><td>{esc(entry.name) if entry.name else 'not recorded'}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Location</th><th>State</th>"
            "<th>Observations</th><th>Closed share</th>"
            "<th>Oldest open</th><th>Latest live</th></tr>" + rows + "</table>"
        )

    def location_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._location_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        locations, _withdrawn, _after = self._location_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "location",
                "live",
                "open",
                "closed",
                "closed_share",
                "sites",
                "observers",
                "severities",
                "oldest_open",
                "oldest_open_since",
                "oldest_open_days",
                "latest_live",
                "latest_live_on",
                "latest_live_days_before",
            ]
        )
        for entry in locations:
            values: list[object] = [
                asof.isoformat(),
                entry.name if entry.name else "not recorded",
                entry.live,
                entry.open,
                entry.closed,
                entry.closed_share,
                len(entry.sites),
                len(entry.observers),
                len(entry.severities),
                entry.oldest,
                entry.oldest_since,
                entry.oldest_days if entry.oldest else "",
                entry.latest,
                entry.latest_on,
                entry.latest_days if entry.latest else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("location-board.csv", out.getvalue())
