"""Inspection board: rounds per site at a date.

A view over the inspection rounds register, not a second
register. 29 CFR 1926.20(b)(2) requires the employer's program
to provide for frequent and regular inspections of the job
sites, materials, and equipment by designated competent
persons (https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20).
That text names no round deadline, so the board is read at an
as-of date the manager enters and a planned round is judged
only against the date entered for it; nothing is assumed or
preselected. Per site the board shows the live rounds dated by
then, done / planned past date / due today, the done share in
Decimal (undefined when the site has no live round), open and
closed observations, and the oldest open observation with its
age. Withdrawn rounds and observations count apart and enter
no live count; rounds and observations dated after the entered
date enter no count. Recording, finishing, withdrawing, or
restoring a round or observation on the inspection screens
moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.done = 0
        self.past = 0
        self.due_today = 0
        self.open_obs = 0
        self.closed_obs = 0
        self.withdrawn_rounds = 0
        self.withdrawn_obs = 0
        self.oldest_open = ""
        self.oldest_open_date = ""

    @property
    def share(self) -> str:
        return _share(self.done, self.live)


class InspectionBoardMixin(BoardCommonMixin):
    def _inspection_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        for row in conn.execute(
            "SELECT * FROM inspections ORDER BY inspection_date, id"
        ):
            if asof is not None and row["inspection_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn_rounds += 1
                continue
            site.live += 1
            if row["status"] == "done":
                site.done += 1
            elif asof is not None:
                if row["inspection_date"] < asof.isoformat():
                    site.past += 1
                else:
                    site.due_today += 1
        for row in conn.execute(
            "SELECT * FROM observations ORDER BY observed_date, id"
        ):
            if asof is not None and row["observed_date"] > asof.isoformat():
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn_obs += 1
            elif row["status"] == "closed":
                site.closed_obs += 1
            else:
                site.open_obs += 1
                if not site.oldest_open_date:
                    site.oldest_open_date = str(row["observed_date"])
                    site.oldest_open = str(row["description"])
        return sorted(sites.values(), key=lambda s: s.name), after

    def _inspection_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Inspection board",
            href="/inspection-board",
        )

    def inspection_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._inspection_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._inspection_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn_rounds for s in sites)
        withdrawn_obs_all = sum(s.withdrawn_obs for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Inspection board</h1>"
            "<p>Inspection rounds per site, from the "
            "<a href='/inspections'>inspection rounds register</a>: "
            "the rounds dated by the date you enter, done, planned "
            "past its date, or due today, and their open and closed "
            "observations. No round deadline is built in; the as-of "
            "date is yours to enter. Record, finish, withdraw, or "
            "restore a round or observation on the inspection "
            "screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which planned "
                "rounds are past their date then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · withdrawn rounds: {withdrawn}"
                f" · withdrawn observations: {withdrawn_obs_all}</div>"
                + form
                + self._inspection_board_table(sites, None)
            )
            return self.html("Inspection board", body)
        with_round = sum(1 for s in sites if s.live)
        done = sum(s.done for s in sites)
        past = sum(s.past for s in sites)
        due_today = sum(s.due_today for s in sites)
        open_obs = sum(s.open_obs for s in sites)
        closed_obs = sum(s.closed_obs for s in sites)
        withdrawn_obs = sum(s.withdrawn_obs for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live round: {with_round}"
            f" · without live round: {len(sites) - with_round}"
            f" · live: {live}"
            f" · done: {done}"
            f" · planned past date: {past}"
            f" · due today: {due_today}"
            f" · done share: {_share(done, live)}"
            f" · open observations: {open_obs}"
            f" · closed observations: {closed_obs}"
            f" · withdrawn rounds: {withdrawn}"
            f" · withdrawn observations: {withdrawn_obs}"
            f" · dated after as-of: {after}</div>"
            + form
            + f"<p><a href='/inspection-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._inspection_board_table(sites, asof)
        )
        return self.html("Inspection board", body)

    def _inspection_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live round"
            elif asof is None:
                state = "live"
            elif site.past:
                state = "planned past date"
            elif site.due_today:
                state = "due today"
            else:
                state = "done"
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
                oldest = ""
            else:
                counts = (
                    f"{site.live} live · {site.done} done · "
                    f"{site.past} planned past date · "
                    f"{site.due_today} due today · "
                    f"{site.open_obs} open observations · "
                    f"{site.closed_obs} closed observations"
                )
                share = site.share
                if site.oldest_open_date:
                    age = (asof - date.fromisoformat(site.oldest_open_date)).days
                    oldest = (
                        f"{esc(site.oldest_open)} "
                        f"({esc(site.oldest_open_date)}, {age} days open)"
                    )
                else:
                    oldest = ""
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td>"
                f"<td>{site.withdrawn_rounds} withdrawn rounds · "
                f"{site.withdrawn_obs} withdrawn observations</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live rounds</th><th>Done share</th>"
            "<th>Oldest open observation</th><th>Withdrawn</th></tr>"
            + rows
            + "</table>"
        )

    def inspection_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._inspection_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._inspection_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "done",
                "planned_past_date",
                "due_today",
                "done_share",
                "open_observations",
                "closed_observations",
                "oldest_open_observation",
                "oldest_open_date",
                "oldest_open_age_days",
                "withdrawn_rounds",
                "withdrawn_observations",
            ]
        )
        for site in sites:
            age: object = (
                (asof - date.fromisoformat(site.oldest_open_date)).days
                if site.oldest_open_date
                else ""
            )
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.done,
                site.past,
                site.due_today,
                site.share,
                site.open_obs,
                site.closed_obs,
                site.oldest_open,
                site.oldest_open_date,
                age,
                site.withdrawn_rounds,
                site.withdrawn_obs,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("inspection-board.csv", out.getvalue())
