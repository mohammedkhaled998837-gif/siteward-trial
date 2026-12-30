"""Heat-plan board: plan checks per site at an entered date.

A view over the heat-plan check register, not a second register.
OSHA's heat guidance is water, rest and shade
(https://www.osha.gov/heat-exposure/water-rest-shade) — guidance,
not a federal heat standard: no federal heat standard sets a
water quantity, a shade area or a rest interval here, so each
check already records readiness against the manager's own site
heat plan and the board is read at a date the manager enters;
nothing is assumed or preselected. Per site the board counts
live checks on or before the entered date, all-ready checks,
checks with gaps and the gap count per element, the all-ready
share in Decimal (undefined when the site has no live check by
then), and the latest live check by then with its gaps named.
Withdrawn checks are counted apart and enter no live count;
checks dated after the entered date enter no count. Recording,
correcting, withdrawing, or restoring a check on the heat-plan
screens moves the board.
"""

import csv
import io
from datetime import date
from typing import cast
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell
from .heat_plan import ready_percent
from .heat_plan_actions import ELEMENTS, check_status, gaps


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.all_ready = 0
        self.with_gaps = 0
        self.gap_counts = {e: 0 for e in ELEMENTS}
        self.withdrawn = 0
        self.latest: Row | None = None

    @property
    def share(self) -> str:
        return ready_percent(self.all_ready, self.live)


class HeatPlanBoardMixin(BoardCommonMixin):
    def _heat_plan_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        rows = conn.execute(
            "SELECT * FROM heat_plan_checks ORDER BY check_date, id"
        ).fetchall()
        for row in rows:
            if asof is not None and row["check_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            missing = gaps(cast(Row, row))
            if missing:
                site.with_gaps += 1
                for element in missing:
                    site.gap_counts[element] += 1
            else:
                site.all_ready += 1
            site.latest = cast(Row, row)
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _heat_plan_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Heat-plan board",
            href="/heat-plan-board",
        )

    def heat_plan_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._heat_plan_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._heat_plan_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Heat-plan board</h1>"
            "<p>Heat-plan checks per site, from the "
            "<a href='/heat-plan'>heat-plan check register</a>: "
            "water, shade, rest and emergency response ready or "
            "not ready as found against your own site heat plan. "
            "OSHA's water/rest/shade guidance sets no quantity "
            "here and no federal heat standard is assumed. "
            "Record, correct, withdraw, or restore a check on "
            "the heat-plan screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the "
                "checks standing then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · all-ready share: undefined"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._heat_plan_board_table(sites, dated=False)
            )
            return self.html("Heat-plan board", body)
        all_ready = sum(s.all_ready for s in sites)
        with_gaps = sum(s.with_gaps for s in sites)
        gap_counts = " · ".join(
            f"{e} gaps: {sum(s.gap_counts[e] for s in sites)}" for e in ELEMENTS
        )
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · live: {live}"
            f" · all-ready: {all_ready}"
            f" · with gaps: {with_gaps}"
            f" · {gap_counts}"
            f" · all-ready share: {ready_percent(all_ready, live)}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
            + form
            + f"<p><a href='/heat-plan-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._heat_plan_board_table(sites, dated=True)
        )
        return self.html("Heat-plan board", body)

    def _heat_plan_board_table(self, sites: list[_Site], *, dated: bool) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live check"
            elif not dated:
                state = "live"
            elif site.latest is not None and gaps(site.latest):
                state = "latest has gaps"
            else:
                state = "latest all-ready"
            if dated:
                counts = (
                    f"{site.live} live · {site.all_ready} all-ready · "
                    f"{site.with_gaps} with gaps · "
                    + " · ".join(f"{e} gaps {site.gap_counts[e]}" for e in ELEMENTS)
                )
                share = site.share
            else:
                counts = f"{site.live} live"
                share = "undefined"
            latest = site.latest
            if dated and latest is not None:
                latest_text = (
                    f"{esc(latest['check_date'])} {esc(latest['shift'])} "
                    f"by {esc(latest['checked_by'])}: "
                    f"{esc(check_status(latest))}"
                )
            else:
                latest_text = ""
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest_text}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live checks</th><th>All-ready share</th>"
            "<th>Latest check</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def heat_plan_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._heat_plan_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._heat_plan_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "all_ready",
                "with_gaps",
                "all_ready_share",
                "water_gaps",
                "shade_gaps",
                "rest_gaps",
                "emergency_gaps",
                "latest_check_date",
                "latest_shift",
                "latest_checked_by",
                "latest_state",
                "withdrawn",
            ]
        )
        for site in sites:
            latest = site.latest
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.all_ready,
                site.with_gaps,
                site.share,
                site.gap_counts["water"],
                site.gap_counts["shade"],
                site.gap_counts["rest"],
                site.gap_counts["emergency"],
                latest["check_date"] if latest is not None else "",
                latest["shift"] if latest is not None else "",
                latest["checked_by"] if latest is not None else "",
                check_status(latest) if latest is not None else "no live check",
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("heat-plan-board.csv", out.getvalue())
