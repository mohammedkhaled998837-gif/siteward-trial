"""Scaffold board: scaffolds per site at an entered date.

A view over the scaffold tag register, not a second register.
29 CFR 1926.451(f)(3) requires scaffolds and scaffold
components to be inspected for visible defects by a competent
person before each work shift and after any occurrence that
could affect structural integrity; a competent person is one
capable of identifying existing and predictable hazards and
authorized to take prompt corrective measures (1926.32(f))
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.451
and https://www.ecfr.gov/current/title-29/section-1926.32).
No paragraph requires a tag or sets an inspection interval, so
the interval stays the one the manager entered for each
scaffold and the board is read at a date the manager enters;
nothing is assumed or preselected, and the board does not
replace the before-shift inspection. Per site the board names
the live scaffolds by status at that date (in service, due
today, overdue, do not use, never inspected, from the latest
standing inspection on or before the date), the oldest overdue
by tag with its due date and days, the standing inspections
to that date, and the in-service share in Decimal (undefined
when the site has no live scaffold then). Sites with no live
scaffold are named, never hidden; withdrawn scaffolds are
counted apart and are never overdue, and scaffolds erected
after the entered date enter no live count. Tagging,
inspecting, correcting, withdrawing, or restoring a scaffold
on the scaffold screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .committee import _csv_cell
from .common import Connection, Fields, Files, Response, esc
from .scaffolds_actions import next_due, scaffold_status


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.in_service = 0
        self.due_today = 0
        self.overdue = 0
        self.do_not_use = 0
        self.never = 0
        self.withdrawn = 0
        self.after = 0
        self.inspections = 0
        self.oldest_tag = ""
        self.oldest_pk = 0
        self.oldest_due = ""
        self.oldest_days = 0

    @property
    def live(self) -> int:
        return (
            self.in_service
            + self.due_today
            + self.overdue
            + self.do_not_use
            + self.never
        )


class ScaffoldBoardMixin(BoardCommonMixin):
    def _scaffold_board_sites(self, conn: Connection, asof: date | None) -> list[_Site]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        rows = conn.execute(
            "SELECT * FROM scaffolds ORDER BY erected_date, id"
        ).fetchall()
        for scaffold in rows:
            site = sites.get(int(scaffold["site_id"]))
            if site is None:
                continue
            if asof is not None and scaffold["erected_date"] > asof.isoformat():
                site.after += 1
                continue
            if scaffold["withdrawn"]:
                site.withdrawn += 1
                continue
            if asof is None:
                # No date entered: no status counts are read.
                continue
            latest = conn.execute(
                "SELECT * FROM scaffold_inspections "
                "WHERE scaffold_pk=? AND withdrawn=0 "
                "AND inspected_date<=? "
                "ORDER BY inspected_date DESC, id DESC LIMIT 1",
                (scaffold["id"], asof.isoformat()),
            ).fetchone()
            site.inspections += int(
                conn.execute(
                    "SELECT COUNT(*) FROM scaffold_inspections "
                    "WHERE scaffold_pk=? AND withdrawn=0 "
                    "AND inspected_date<=?",
                    (scaffold["id"], asof.isoformat()),
                ).fetchone()[0]
            )
            status = scaffold_status(scaffold, latest, asof.isoformat())
            if status == "in service":
                site.in_service += 1
            elif status == "due today":
                site.due_today += 1
            elif status == "overdue":
                site.overdue += 1
                due = next_due(scaffold, latest)
                days = (asof - date.fromisoformat(due)).days
                if days > site.oldest_days:
                    site.oldest_days = days
                    site.oldest_tag = str(scaffold["tag_id"])
                    site.oldest_pk = int(scaffold["id"])
                    site.oldest_due = due
            elif status == "do not use":
                site.do_not_use += 1
            elif status == "never inspected":
                site.never += 1
        return sorted(sites.values(), key=lambda s: s.name)

    def _scaffold_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Scaffold board",
            href="/scaffold-board",
        )

    def scaffold_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._scaffold_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Scaffold board</h1>"
            "<p>Scaffolds per site, from the "
            "<a href='/scaffolds'>scaffold tag register</a>: live "
            "scaffolds by status at the date you enter, from the "
            "latest standing inspection on or before it and the "
            "interval entered for each scaffold, and the "
            "in-service share. No interval is assumed and the "
            "board does not replace the competent-person "
            "inspection before each work shift; tag, inspect, "
            "correct, withdraw, or restore a scaffold on the "
            "scaffold screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "scaffolds are in service, due, overdue, do not "
                "use, or never inspected; no date is assumed.</p>" + form
            )
            return self.html("Scaffold board", body)
        sites = self._scaffold_board_sites(conn, asof)
        with_live = sum(1 for s in sites if s.live)
        summary = (
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live scaffold: {with_live}"
            f" · no live scaffold: {len(sites) - with_live}"
            f" · live scaffolds: {sum(s.live for s in sites)}"
            f" · in service: {sum(s.in_service for s in sites)}"
            f" · due today: {sum(s.due_today for s in sites)}"
            f" · overdue: {sum(s.overdue for s in sites)}"
            f" · do not use: {sum(s.do_not_use for s in sites)}"
            f" · never inspected: {sum(s.never for s in sites)}"
            f" · withdrawn: {sum(s.withdrawn for s in sites)}"
            f" · erected after as-of: {sum(s.after for s in sites)}"
            f" · standing inspections: {sum(s.inspections for s in sites)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/scaffold-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._scaffold_board_table(sites)
        )
        return self.html("Scaffold board", body)

    def _scaffold_board_table(self, sites: list[_Site]) -> str:
        rows = ""
        for site in sites:
            if not site.live:
                rows += (
                    f"<tr><td>{esc(site.name)}</td>"
                    "<td>no live scaffold</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{site.withdrawn} withdrawn · "
                    f"{site.after} erected after as-of</td></tr>"
                )
                continue
            oldest = ""
            if site.oldest_tag:
                oldest = (
                    f" · oldest overdue <a href='/scaffolds/{site.oldest_pk}'>"
                    f"{esc(site.oldest_tag)}</a> due {site.oldest_due}, "
                    f"overdue {site.oldest_days} days"
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{site.live} live · in service {site.in_service} · "
                f"due today {site.due_today} · overdue {site.overdue} · "
                f"do not use {site.do_not_use} · "
                f"never inspected {site.never} · "
                f"standing inspections {site.inspections}</td>"
                f"<td>overdue {site.overdue}{oldest}</td>"
                f"<td>{_share(site.in_service, site.live)}</td>"
                f"<td>{site.withdrawn} withdrawn · "
                f"{site.after} erected after as-of</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>Scaffolds</th>"
            "<th>Inspection</th><th>In-service share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def scaffold_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._scaffold_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._scaffold_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live_scaffolds",
                "in_service",
                "due_today",
                "overdue",
                "do_not_use",
                "never_inspected",
                "in_service_share",
                "oldest_overdue_tag",
                "oldest_overdue_due",
                "oldest_overdue_days",
                "standing_inspections",
                "withdrawn",
                "erected_after_asof",
            ]
        )
        for site in sites:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        asof.isoformat(),
                        site.name,
                        site.live,
                        site.in_service,
                        site.due_today,
                        site.overdue,
                        site.do_not_use,
                        site.never,
                        _share(site.in_service, site.live),
                        site.oldest_tag,
                        site.oldest_due,
                        site.oldest_days if site.oldest_tag else "",
                        site.inspections,
                        site.withdrawn,
                        site.after,
                    ]
                ]
            )
        return self.download("scaffold-board.csv", out.getvalue())
