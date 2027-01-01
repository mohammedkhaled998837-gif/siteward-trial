"""Hours board: worked hours per site at an entered date.

A view over the hours entries, not a second register. Hours are
the denominator of the incident rates under OSHA 29 CFR 1904
(https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1904),
so the board reads the same entries the rates read, at a date
the manager enters; nothing is assumed or preselected. Only a
period that has ended on or before the entered date is counted
complete. A period spanning the entered date is named in
progress and counted apart — it is never pro-rated, because no
rule here says how its hours fall inside the period — and a
period starting after the date enters no count. Per site the
board counts complete entries, their total hours in Decimal,
the distinct workers named on them (the header worker count
is distinct across sites, counted once; per-site worker
counts overlap and must not be added), the site's share of all
counted hours in Decimal (0.00% when the site counted none of
a positive total; undefined only when no hours are counted at
all), and the latest complete period end. Importing hours
or correcting an entry on the Hours screen moves the board.
"""

import csv
import io
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from ..forms_tables import display_hours
from .boards_common import (
    BoardCommonMixin,
    exact_decimal_sum,
    exact_share_text,
)
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.entries = 0
        self.total = Decimal(0)
        self.workers: set[str] = set()
        self.in_progress = 0
        self.latest_end = ""


class HoursBoardMixin(BoardCommonMixin):
    def _hours_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        rows = conn.execute(
            "SELECT * FROM hours_entries ORDER BY period_end, id"
        ).fetchall()
        for row in rows:
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if asof is not None:
                if row["period_start"] > asof.isoformat():
                    after += 1
                    continue
                if row["period_end"] > asof.isoformat():
                    site.in_progress += 1
                    continue
            site.entries += 1
            site.total = exact_decimal_sum((site.total, Decimal(str(row["hours"]))))
            if row["employee_id"]:
                site.workers.add(str(row["employee_id"]))
            if row["period_end"] > site.latest_end:
                site.latest_end = str(row["period_end"])
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _hours_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Hours board",
            href="/hours-board",
        )

    def hours_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._hours_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._hours_board_sites(conn, asof)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Hours board</h1>"
            "<p>Worked hours per site, from the "
            "<a href='/hours'>hours entries</a> the incident rates "
            "read as their denominator. Only periods ended by the "
            "date you enter are counted; a period spanning it is "
            "named in progress and never pro-rated. Import hours "
            "or correct an entry on the Hours screen and the "
            "board moves.</p>"
        )
        if asof is None:
            entries = sum(s.entries for s in sites)
            body = (
                intro + "<p>Enter the as-of date to read the "
                "complete periods standing then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · entries: {entries}"
                f" · share: undefined</div>"
                + form
                + self._hours_board_table(sites, dated=False)
            )
            return self.html("Hours board", body)
        entries = sum(s.entries for s in sites)
        total = exact_decimal_sum(s.total for s in sites)
        workers = len(set().union(*(s.workers for s in sites))) if sites else 0
        in_progress = sum(s.in_progress for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · complete entries: {entries}"
            f" · total hours: {display_hours(total)}"
            f" · workers: {workers} (distinct across sites, "
            "counted once — do not add the per-site worker counts)"
            f" · in progress: {in_progress}"
            f" · after as-of: {after}</div>"
            + form
            + f"<p><a href='/hours-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._hours_board_table(sites, dated=True)
        )
        return self.html("Hours board", body)

    def _hours_board_table(self, sites: list[_Site], *, dated: bool) -> str:
        total = exact_decimal_sum(s.total for s in sites)
        rows = ""
        for site in sites:
            if not dated:
                state = "entries recorded" if site.entries else "no entries"
                counts = f"{site.entries} entries"
                share = "undefined"
                latest = ""
            else:
                state = "complete hours" if site.entries else "no complete hours"
                counts = (
                    f"{site.entries} complete entries · "
                    f"{display_hours(site.total)} hours · "
                    f"{len(site.workers)} workers at this site · "
                    f"{site.in_progress} in progress"
                )
                share = exact_share_text(site.total, total)
                latest = site.latest_end
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(latest)}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Complete periods</th><th>Share of counted hours</th>"
            "<th>Latest period end</th></tr>" + rows + "</table>"
        )

    def hours_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._hours_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._hours_board_sites(conn, asof)
        total = exact_decimal_sum(s.total for s in sites)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "complete_entries",
                "total_hours",
                "workers_at_site_distinct_do_not_add",
                "share_of_counted_hours",
                "in_progress",
                "latest_period_end",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.entries,
                display_hours(site.total),
                len(site.workers),
                exact_share_text(site.total, total),
                site.in_progress,
                site.latest_end,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("hours-board.csv", out.getvalue())
