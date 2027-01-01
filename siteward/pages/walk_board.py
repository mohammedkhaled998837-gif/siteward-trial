"""Safety walk board: walks and findings per site as of a day.

A view over the management safety walks register for the as-of
date the manager chooses: per site the standing walks on or
before that day, their live findings open / closed / overdue
(open past the due date set on the walk), the closed share in
Decimal (undefined with no live findings, never zero), the
latest walk, the oldest overdue due date with its days, and the
owners named on overdue findings. No second register: recording,
closing, reopening, correcting, withdrawing, or restoring a walk
or finding on the safety walks screen moves the board.
Withdrawn walks, withdrawn findings on standing walks, and walks
after the chosen day are counted apart and enter no site count;
a site with no standing walk by then is named apart.

29 CFR 1926.20(b)(2) requires programs to provide for frequent
and regular inspections of the job sites, materials, and
equipment to be made by competent persons designated by the
employers
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20);
that text sets no walk frequency, no severity scale and no
closing deadline, so the walk date, priority wording, owner and
due date shown are the ones entered on each walk.
"""

import csv
import io
from datetime import date

from ..importing_common import identity_key
from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.walks = 0
        self.latest_walk = ""
        self.findings: list[Row] = []

    @property
    def open_(self) -> list[Row]:
        return [f for f in self.findings if not f["closed_date"]]

    @property
    def closed(self) -> int:
        return len(self.findings) - len(self.open_)

    def overdue(self, asof: date) -> list[Row]:
        return [f for f in self.open_ if date.fromisoformat(str(f["due_date"])) < asof]


class WalkBoardMixin(PageMixin):
    # CorrectRecordsMixin provides these earlier in the MRO.
    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def _walk_board(
        self, conn: Connection, asof: date
    ) -> tuple[list[_Site], int, int, int]:
        rows = conn.execute("SELECT id, name FROM sites ORDER BY name, id").fetchall()
        sites = [_Site(str(row["name"])) for row in rows]
        by_id = {int(row["id"]): site for row, site in zip(rows, sites, strict=True)}
        walks = conn.execute(
            "SELECT * FROM safety_walks ORDER BY walk_date, id"
        ).fetchall()
        withdrawn_walks = 0
        after = 0
        live_walk_ids: dict[int, _Site] = {}
        for walk in walks:
            if walk["withdrawn"]:
                withdrawn_walks += 1
                continue
            if str(walk["walk_date"]) > asof.isoformat():
                after += 1
                continue
            site = by_id[int(walk["site_id"])]
            site.walks += 1
            site.latest_walk = str(walk["walk_date"])
            live_walk_ids[int(walk["id"])] = site
        withdrawn_findings = 0
        for finding in conn.execute(
            "SELECT * FROM safety_findings ORDER BY due_date, id"
        ):
            found_site = live_walk_ids.get(int(finding["walk_id"]))
            if found_site is None:
                continue
            if finding["withdrawn"]:
                withdrawn_findings += 1
                continue
            found_site.findings.append(finding)
        return sites, withdrawn_walks, withdrawn_findings, after

    def walk_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Safety walk board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        sites, withdrawn_walks, withdrawn_findings, after = self._walk_board(conn, asof)
        with_walk = [s for s in sites if s.walks]
        findings = sum(len(s.findings) for s in sites)
        open_ = sum(len(s.open_) for s in sites)
        closed = findings - open_
        overdue = [f for s in sites for f in s.overdue(asof)]
        body = (
            "<h1>Safety walk board</h1>"
            f"<p>Management safety walks per site as of "
            f"{asof.isoformat()}, from the walks and findings "
            "register. 29 CFR 1926.20(b)(2) requires frequent and "
            "regular inspections by competent persons; it sets no "
            "walk frequency or closing deadline, so the dates, "
            "owners and due dates shown are the ones entered on "
            "each walk. Record, close, reopen, correct, withdraw, "
            "or restore on the "
            "<a href='/safety-walk'>safety walks screen</a> and "
            "the board moves.</p>"
            "<form method='get' action='/walk-board'>"
            f"<label>As of <input name='asof' value='{asof.isoformat()}'>"
            "</label> <button>Show board</button></form>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with a walk: {len(with_walk)}"
            f" · without a walk: {len(sites) - len(with_walk)}"
            f" · walks: {sum(s.walks for s in sites)}"
            f" · findings: {findings}"
            f" · open: {open_}"
            f" · closed: {closed}"
            f" · overdue: {len(overdue)}"
            f" · closed share: {_share(closed, findings)}"
            f" · withdrawn walks: {withdrawn_walks}"
            f" · withdrawn findings: {withdrawn_findings}"
            f" · walks after as-of: {after}</div>"
            f"<p><a href='/walk-board.csv?asof={asof.isoformat()}'>"
            "Download walk board CSV</a></p>"
        )
        for site in sites:
            if not site.walks:
                body += (
                    f"<h2>{esc(site.name)}</h2>"
                    "<p>no walk recorded by this day · "
                    "closed share: undefined</p>"
                )
                continue
            site_overdue = site.overdue(asof)
            oldest = ""
            if site_overdue:
                due = min(str(f["due_date"]) for f in site_overdue)
                days = (asof - date.fromisoformat(due)).days
                oldest = f" · oldest overdue due {due} ({days} days overdue)"
            # One owner respelled with different case or spacing is
            # the same owner, never two lines splitting the count;
            # the first recorded spelling stays the displayed name.
            owners: dict[str, tuple[str, int]] = {}
            for finding in site_overdue:
                key = identity_key(str(finding["owner"]))
                name, count = owners.get(key, (str(finding["owner"]), 0))
                owners[key] = (name, count + 1)
            owner_text = "".join(
                f"<li>{esc(owner)}: {count} overdue</li>"
                for owner, count in sorted(owners.values())
            )
            body += (
                f"<h2>{esc(site.name)}</h2>"
                f"<p>walks: {site.walks}"
                f" · latest walk {esc(site.latest_walk)}"
                f" · findings: {len(site.findings)}"
                f" · open: {len(site.open_)}"
                f" · closed: {site.closed}"
                f" · overdue: {len(site_overdue)}"
                f" · closed share: {_share(site.closed, len(site.findings))}"
                f"{oldest}</p>" + (f"<ul>{owner_text}</ul>" if owner_text else "")
            )
        return self.html("Safety walk board", body)

    def walk_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Safety walk board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        sites, _ww, _wf, _after = self._walk_board(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "walks",
                "findings",
                "open",
                "closed",
                "overdue",
                "closed_share",
                "latest_walk",
                "oldest_overdue_due",
            ]
        )
        for site in sites:
            site_overdue = site.overdue(asof)
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        asof.isoformat(),
                        site.name,
                        site.walks,
                        len(site.findings),
                        len(site.open_),
                        site.closed,
                        len(site_overdue),
                        _share(site.closed, len(site.findings)),
                        site.latest_walk,
                        min((str(f["due_date"]) for f in site_overdue), default=""),
                    )
                ]
            )
        return self.download("walk-board.csv", out.getvalue())
