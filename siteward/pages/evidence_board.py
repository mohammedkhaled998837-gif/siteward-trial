"""Evidence board: photo/evidence coverage per site at a date.

A view over the existing photo/evidence files, not a second
register. Observations are recorded with phone photos, original
kept (README, Inspections), and closing an action requires
evidence photo/document and/or a closing note (README,
Actions); no photo quota is built in. The board is read at an
as-of date the manager enters and nothing is assumed or
preselected. Per site it shows the live observations dated by
then with and without a photo and the photo coverage, and the
actions closed by then with and without an evidence file and
the evidence share, both in Decimal and undefined on an empty
base. Files carry no date of their own, so a file counts with
its observation or action as now recorded, named as such;
withdrawn observations and records dated after the entered
date enter no coverage count. Adding a photo on the inspection
screens or closing an action with evidence moves the board.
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
        self.with_photo = 0
        self.without_photo = 0
        self.closed = 0
        self.with_evidence = 0
        self.without_evidence = 0
        self.oldest_date = ""
        self.oldest_text = ""

    @property
    def coverage(self) -> str:
        return _share(self.with_photo, self.live)

    @property
    def evidence_share(self) -> str:
        return _share(self.with_evidence, self.closed)


class EvidenceBoardMixin(BoardCommonMixin):
    def _evidence_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int, int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        withdrawn = 0
        after = 0
        for row in conn.execute(
            "SELECT o.*, EXISTS(SELECT 1 FROM photos p "
            "WHERE p.observation_id=o.id) AS has_photo "
            "FROM observations o ORDER BY o.observed_date, o.id"
        ):
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if asof is not None and row["observed_date"] > asof.isoformat():
                after += 1
                continue
            if row["withdrawn"]:
                withdrawn += 1
                continue
            site.live += 1
            if row["has_photo"]:
                site.with_photo += 1
            else:
                site.without_photo += 1
                if not site.oldest_date:
                    site.oldest_date = str(row["observed_date"])
                    site.oldest_text = str(row["description"])
        for row in conn.execute(
            "SELECT a.*, EXISTS(SELECT 1 FROM photos p "
            "WHERE p.action_id=a.id) AS has_file FROM actions a "
            "WHERE a.status='closed' ORDER BY a.id"
        ):
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            closed_date = str(row["closed_date"] or "")
            if asof is not None and closed_date > asof.isoformat():
                after += 1
                continue
            site.closed += 1
            if row["has_file"]:
                site.with_evidence += 1
            else:
                site.without_evidence += 1
        return list(sites.values()), withdrawn, after

    def _evidence_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Evidence board",
            href="/evidence-board",
        )

    def evidence_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._evidence_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        sites, withdrawn, after = self._evidence_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        with_photo = sum(s.with_photo for s in sites)
        without_photo = sum(s.without_photo for s in sites)
        closed = sum(s.closed for s in sites)
        with_evidence = sum(s.with_evidence for s in sites)
        without_evidence = sum(s.without_evidence for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Evidence board</h1>"
            "<p>Photo and evidence coverage per site, from the "
            "<a href='/inspections'>inspection observations</a> and "
            "the <a href='/actions'>corrective actions</a>: live "
            "observations dated by the date you enter, with and "
            "without a photo, and actions closed by then, with "
            "and without an evidence file. Files carry no date of "
            "their own, so a file counts with its observation or "
            "action as now recorded. No photo quota is built in; "
            "the as-of date is yours to enter. Add a photo on "
            "the inspection screens or close an action with "
            "evidence and the board moves.</p>"
        )
        coverage = "undefined" if asof is None else _share(with_photo, live)
        share = "undefined" if asof is None else _share(with_evidence, closed)
        summary = (
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · live observations: {live}"
            f" · with photo: {with_photo}"
            f" · without photo: {without_photo}"
            f" · photo coverage: {coverage}"
            f" · closed actions: {closed}"
            f" · with evidence file: {with_evidence}"
            f" · without evidence file: {without_evidence}"
            f" · evidence share: {share}"
            f" · withdrawn observations: {withdrawn}"
            f" · dated after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which observations "
                "and closed actions stood by then; no date is "
                "assumed.</p>"
                + summary
                + form
                + self._evidence_board_table(sites, None)
            )
            return self.html("Evidence board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/evidence-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._evidence_board_table(sites, asof)
        )
        return self.html("Evidence board", body)

    def _evidence_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0 and site.closed == 0:
                state = "nothing recorded"
            elif site.without_photo or site.without_evidence:
                state = "gaps"
            else:
                state = "covered"
            counts = (
                f"{site.live} live · {site.with_photo} with photo · "
                f"{site.without_photo} without photo · "
                f"{site.closed} closed · "
                f"{site.with_evidence} with evidence file · "
                f"{site.without_evidence} without evidence file"
            )
            coverage = "undefined" if asof is None else site.coverage
            share = "undefined" if asof is None else site.evidence_share
            oldest = ""
            if site.oldest_date and asof is not None:
                age = (asof - date.fromisoformat(site.oldest_date)).days
                oldest = (
                    f"{esc(site.oldest_text)} on {esc(site.oldest_date)}, "
                    f"{age} days without a photo"
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{coverage}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Observations and closed actions</th>"
            "<th>Photo coverage</th><th>Evidence share</th>"
            "<th>Oldest without a photo</th></tr>" + rows + "</table>"
        )

    def evidence_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._evidence_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _withdrawn, _after = self._evidence_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live_observations",
                "with_photo",
                "without_photo",
                "photo_coverage",
                "closed_actions",
                "with_evidence_file",
                "without_evidence_file",
                "evidence_share",
                "oldest_without_photo_date",
                "oldest_without_photo",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.with_photo,
                site.without_photo,
                site.coverage,
                site.closed,
                site.with_evidence,
                site.without_evidence,
                site.evidence_share,
                site.oldest_date,
                site.oldest_text,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("evidence-board.csv", out.getvalue())
