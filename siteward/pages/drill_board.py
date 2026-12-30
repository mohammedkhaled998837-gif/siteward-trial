"""Drill board: latest live drill per site at an entered date.

A view over the emergency drills register, not a second register.
29 CFR 1926.35(b)(3) requires the emergency action plan to include
procedures to account for all employees after emergency evacuation
has been completed, and 1926.35(e) covers training and reviewing
the plan (https://www.osha.gov/laws-regs/regulations/standardnumber
/1926/1926.35). That text sets no drill frequency and no
evacuation-time target, so the cadence stays the one the manager
entered for each drill, the evacuation time is shown as measured,
and the board is read at a date the manager enters; nothing is
assumed or preselected. Per site the board names the latest live
drill, its next due date (drill date plus entered cadence), whether
that date is overdue, due today, or in date at the entered date,
the accounted share in Decimal (undefined when a site has no live
drill), and open and overdue findings. Sites with no live drill are
named, never hidden; withdrawn drills are counted apart and enter
no state, and drills after the entered date enter no count.
Recording, correcting, withdrawing, or restoring a drill on the
drills screen moves the board.
"""

import csv
import io
from datetime import date
from typing import cast
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell, missing, next_due


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.latest: Row | None = None
        self.live = 0
        self.withdrawn = 0
        self.open_findings = 0
        self.overdue_findings = 0

    def state(self, asof: date) -> str:
        if self.latest is None:
            return "no live drill"
        due = date.fromisoformat(next_due(self.latest))
        if due < asof:
            return "overdue"
        if due == asof:
            return "due today"
        return "in date"

    def days(self, asof: date) -> int:
        if self.latest is None:
            return 0
        due = date.fromisoformat(next_due(self.latest))
        return abs((asof - due).days)


class DrillBoardMixin(BoardCommonMixin):
    def _drill_board_sites(self, conn: Connection, asof: date | None) -> list[_Site]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        drills = conn.execute(
            "SELECT * FROM emergency_drills ORDER BY drill_date, id"
        ).fetchall()
        for drill in drills:
            if asof is not None and drill["drill_date"] > asof.isoformat():
                continue
            site = sites.get(int(drill["site_id"]))
            if site is None:
                continue
            if drill["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            site.latest = cast(Row, drill)
        findings = conn.execute(
            "SELECT f.due_date, d.site_id, a.status AS action_status "
            "FROM drill_findings f "
            "JOIN emergency_drills d ON d.id=f.drill_id "
            "LEFT JOIN actions a ON a.id=f.action_id "
            "WHERE d.withdrawn=0"
            + (" AND d.drill_date<=?" if asof is not None else ""),
            (asof.isoformat(),) if asof is not None else (),
        ).fetchall()
        for finding in findings:
            if finding["action_status"] == "closed":
                continue
            site = sites.get(int(finding["site_id"]))
            if site is None:
                continue
            site.open_findings += 1
            if asof is not None and finding["due_date"] < asof.isoformat():
                site.overdue_findings += 1
        return sorted(sites.values(), key=lambda s: s.name)

    def _drill_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Drill board",
            href="/drill-board",
        )

    def drill_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._drill_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites = self._drill_board_sites(conn, asof)
        with_live = sum(1 for s in sites if s.latest is not None)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Drill board</h1>"
            "<p>The latest live drill per site, from the "
            "<a href='/drills'>emergency drills register</a>: next "
            "due is the drill date plus the cadence in days entered "
            "for that drill, and the accounted share is accounted "
            "over expected at the assembly point. No drill "
            "frequency and no evacuation-time target is assumed; "
            "record, correct, withdraw, or restore a drill on the "
            "drills screen and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which sites are "
                "overdue, due today, or in date then; no date is "
                "assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · with live drill: {with_live}"
                f" · no live drill: {len(sites) - with_live}"
                f" · live drills: {live}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._drill_board_table(sites, None)
            )
            return self.html("Drill board", body)
        overdue = sum(1 for s in sites if s.state(asof) == "overdue")
        due_today = sum(1 for s in sites if s.state(asof) == "due today")
        in_date = sum(1 for s in sites if s.state(asof) == "in date")
        open_findings = sum(s.open_findings for s in sites)
        overdue_findings = sum(s.overdue_findings for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live drill: {with_live}"
            f" · no live drill: {len(sites) - with_live}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · in date: {in_date}"
            f" · live drills: {live}"
            f" · withdrawn: {withdrawn}"
            f" · open findings: {open_findings}"
            f" · overdue findings: {overdue_findings}</div>"
            + form
            + f"<p><a href='/drill-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._drill_board_table(sites, asof)
        )
        return self.html("Drill board", body)

    def _drill_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            drill = site.latest
            if drill is None:
                rows += (
                    f"<tr><td>{esc(site.name)}</td>"
                    "<td>no live drill</td><td></td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{site.live} live · {site.withdrawn} withdrawn</td>"
                    f"<td>{site.open_findings} "
                    f"(overdue {site.overdue_findings})</td></tr>"
                )
                continue
            state = site.state(asof) if asof is not None else "latest live"
            if asof is not None and state == "overdue":
                state = f"overdue {site.days(asof)} days"
            elif asof is not None and state == "in date":
                state = f"in date, {site.days(asof)} days left"
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td><a href='/drills/{drill['id']}'>"
                f"{esc(drill['drill_id'])}</a> {esc(drill['drill_date'])}"
                f" {esc(drill['kind'])}, "
                f"{drill['evacuation_seconds']} seconds, expected "
                f"{drill['expected_headcount']} · accounted "
                f"{drill['accounted_headcount']} · missing "
                f"{missing(drill)}</td>"
                f"<td>{next_due(drill)}</td>"
                "<td>"
                + _share(
                    int(drill["accounted_headcount"]),
                    int(drill["expected_headcount"]),
                )
                + "</td>"
                f"<td>{site.live} live · {site.withdrawn} withdrawn</td>"
                f"<td>{site.open_findings} "
                f"(overdue {site.overdue_findings})</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Latest live drill</th><th>Next due</th>"
            "<th>Accounted share</th><th>Drills</th>"
            "<th>Open findings</th></tr>" + rows + "</table>"
        )

    def drill_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._drill_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._drill_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "state",
                "days",
                "latest_drill_id",
                "latest_drill_date",
                "kind",
                "evacuation_seconds",
                "expected_headcount",
                "accounted_headcount",
                "missing_headcount",
                "accounted_share",
                "next_due",
                "live_drills",
                "withdrawn_drills",
                "open_findings",
                "overdue_findings",
            ]
        )
        for site in sites:
            drill = site.latest
            if drill is None:
                values: list[object] = [
                    asof.isoformat(),
                    site.name,
                    "no live drill",
                    0,
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "undefined",
                    "",
                    site.live,
                    site.withdrawn,
                    site.open_findings,
                    site.overdue_findings,
                ]
            else:
                values = [
                    asof.isoformat(),
                    site.name,
                    site.state(asof),
                    site.days(asof),
                    drill["drill_id"],
                    drill["drill_date"],
                    drill["kind"],
                    drill["evacuation_seconds"],
                    drill["expected_headcount"],
                    drill["accounted_headcount"],
                    missing(drill),
                    _share(
                        int(drill["accounted_headcount"]),
                        int(drill["expected_headcount"]),
                    ),
                    next_due(drill),
                    site.live,
                    site.withdrawn,
                    site.open_findings,
                    site.overdue_findings,
                ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("drill-board.csv", out.getvalue())
