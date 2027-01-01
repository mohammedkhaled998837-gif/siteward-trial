"""JHA board: job hazard analyses per site at an entered date.

A view over the job hazard analysis register, not a second
register. OSHA's job hazard analysis guidance is to select the
job, analyze its steps, look for hazards, select and review
controls, then review the analysis and update it as the job
changes (https://www.osha.gov/sites/default/files/
Job_Hazard_Analysis_Worksheet.pdf). No source sets a review
period, so the review-due date stays the one the manager entered
for each analysis and the board is read at a date the manager
enters; nothing is assumed or preselected. Per site the board
names the live analyses by status (reviewed, signed; a draft
is named apart and enters no live count), the
ones past their entered review-due date and due that day, the
oldest overdue by name with its days, the job steps on live
analyses, and the signed share in Decimal (undefined when the
site has no live analysis). Sites with no live analysis are
named, never hidden; withdrawn analyses are counted apart and
are never overdue, and analyses prepared after the entered date
enter no live count. Creating, stepping, reviewing, signing,
revising, withdrawing, or restoring an analysis on the JHA
screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .committee import _csv_cell
from .common import Connection, Fields, Files, Response, esc


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.draft = 0
        self.reviewed = 0
        self.signed = 0
        self.withdrawn = 0
        self.after = 0
        self.overdue = 0
        self.due_today = 0
        self.steps = 0
        self.oldest_id = ""
        self.oldest_pk = 0
        self.oldest_due = ""
        self.oldest_days = 0

    @property
    def live(self) -> int:
        return self.reviewed + self.signed


class JhaBoardMixin(BoardCommonMixin):
    def _jha_board_sites(self, conn: Connection, asof: date | None) -> list[_Site]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        rows = conn.execute(
            "SELECT j.*, (SELECT COUNT(*) FROM jha_steps s "
            "WHERE s.jha_id=j.id) AS step_count "
            "FROM job_hazard_analyses j ORDER BY j.jha_id"
        ).fetchall()
        for jha in rows:
            site = sites.get(int(jha["site_id"]))
            if site is None:
                continue
            if asof is not None and jha["prepared_date"] > asof.isoformat():
                site.after += 1
                continue
            if jha["status"] == "withdrawn":
                site.withdrawn += 1
                continue
            if jha["status"] == "draft":
                site.draft += 1
            elif jha["status"] == "reviewed":
                site.reviewed += 1
            elif jha["status"] == "signed":
                site.signed += 1
            site.steps += int(jha["step_count"])
            if asof is None:
                continue
            due = date.fromisoformat(str(jha["review_due_date"]))
            if due < asof:
                site.overdue += 1
                days = (asof - due).days
                if days > site.oldest_days:
                    site.oldest_days = days
                    site.oldest_id = str(jha["jha_id"])
                    site.oldest_pk = int(jha["id"])
                    site.oldest_due = due.isoformat()
            elif due == asof:
                site.due_today += 1
        return sorted(sites.values(), key=lambda s: s.name)

    def _jha_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="JHA board",
            href="/jha-board",
        )

    def jha_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._jha_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites = self._jha_board_sites(conn, asof)
        with_live = sum(1 for s in sites if s.live)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>JHA board</h1>"
            "<p>Job hazard analyses per site, from the "
            "<a href='/jha'>job hazard analysis register</a>: live "
            "analyses by status, the ones past the review-due date "
            "entered for each analysis, and the signed share. No "
            "review period is assumed; create, step, review, sign, "
            "revise, withdraw, or restore an analysis on the JHA "
            "screens and the board moves.</p>"
        )
        summary = (
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live analysis: {with_live}"
            f" · no live analysis: {len(sites) - with_live}"
            f" · live analyses: {sum(s.live for s in sites)}"
            f" · draft: {sum(s.draft for s in sites)}"
            f" · reviewed: {sum(s.reviewed for s in sites)}"
            f" · signed: {sum(s.signed for s in sites)}"
            f" · withdrawn: {sum(s.withdrawn for s in sites)}"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "analyses are overdue review or due that day; no "
                "date is assumed.</p>"
                + summary
                + "</div>"
                + form
                + self._jha_board_table(sites, None)
            )
            return self.html("JHA board", body)
        summary += (
            f" · prepared after as-of: {sum(s.after for s in sites)}"
            f" · overdue review: {sum(s.overdue for s in sites)}"
            f" · due today: {sum(s.due_today for s in sites)}"
            f" · steps: {sum(s.steps for s in sites)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/jha-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._jha_board_table(sites, asof)
        )
        return self.html("JHA board", body)

    def _jha_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if not site.live:
                rows += (
                    f"<tr><td>{esc(site.name)}</td>"
                    "<td>no live analysis</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{site.withdrawn} withdrawn · "
                    f"{site.after} prepared after as-of</td></tr>"
                )
                continue
            oldest = ""
            if asof is not None and site.oldest_id:
                oldest = (
                    f" · oldest overdue <a href='/jha/{site.oldest_pk}'>"
                    f"{esc(site.oldest_id)}</a> due {site.oldest_due}, "
                    f"overdue {site.oldest_days} days"
                )
            review = ""
            if asof is not None:
                review = (
                    f"overdue review {site.overdue} · "
                    f"due today {site.due_today}{oldest}"
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{site.live} live · draft {site.draft} · "
                f"reviewed {site.reviewed} · signed {site.signed} · "
                f"steps {site.steps}</td>"
                f"<td>{review}</td>"
                f"<td>{_share(site.signed, site.live)}</td>"
                f"<td>{site.withdrawn} withdrawn · "
                f"{site.after} prepared after as-of</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>Analyses</th>"
            "<th>Review</th><th>Signed share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def jha_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._jha_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._jha_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live_analyses",
                "draft",
                "reviewed",
                "signed",
                "signed_share",
                "overdue_review",
                "due_today",
                "oldest_overdue_id",
                "oldest_overdue_due",
                "oldest_overdue_days",
                "steps",
                "withdrawn",
                "prepared_after_asof",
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
                        site.draft,
                        site.reviewed,
                        site.signed,
                        _share(site.signed, site.live),
                        site.overdue,
                        site.due_today,
                        site.oldest_id,
                        site.oldest_due,
                        site.oldest_days if site.oldest_id else "",
                        site.steps,
                        site.withdrawn,
                        site.after,
                    ]
                ]
            )
        return self.download("jha-board.csv", out.getvalue())
