"""Preparer board: job hazard analyses per preparer at a date.

A view over the job hazard analysis register, not a second
register. OSHA's job hazard analysis guidance is to select the
job, analyze its steps, look for hazards, select and review
controls, then review the analysis and update it as the job
changes (README, Job hazard analyses,
https://www.osha.gov/sites/default/files/
Job_Hazard_Analysis_Worksheet.pdf). No source sets a review
period, so the review-due date stays the one the manager
entered for each analysis, and no preparer quota or
signed-share target is assumed; each preparer is read as
recorded, a blank one shown as not recorded and never merged
into a person. The board is read at a date the manager enters;
nothing is assumed or preselected. Per preparer it names the
live analyses by status (reviewed, signed; a draft
is named apart and enters no live count), the ones
past their entered review-due date and due that day, the
signed share in Decimal (undefined when the preparer has no
live analysis), the sites and job steps touched, the oldest
overdue analysis by name with its days, and the latest live
analysis by name with the days before the entered date it was
prepared. Withdrawn analyses are counted apart and are never
overdue, analyses prepared after the entered date enter no
live count, and a preparer with no live analysis is named,
never hidden. Creating, stepping, reviewing, signing,
revising, withdrawing, or restoring an analysis on the JHA
screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .committee import _csv_cell
from .common import Connection, Fields, Files, Response, esc


class _Preparer:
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
        self.sites: set[int] = set()
        self.oldest_id = ""
        self.oldest_pk = 0
        self.oldest_due = ""
        self.oldest_days = 0
        self.latest_id = ""
        self.latest_pk = 0
        self.latest_prepared = ""

    @property
    def live(self) -> int:
        return self.reviewed + self.signed


class PreparerBoardMixin(BoardCommonMixin):
    def _preparer_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Preparer]:
        preparers: dict[str, _Preparer] = {}
        rows = conn.execute(
            "SELECT j.*, (SELECT COUNT(*) FROM jha_steps s "
            "WHERE s.jha_id=j.id) AS step_count "
            "FROM job_hazard_analyses j ORDER BY j.prepared_date, j.id"
        ).fetchall()
        for jha in rows:
            name = str(jha["prepared_by"])
            preparer = preparers.setdefault(identity_key(name), _Preparer(name))
            if asof is not None and jha["prepared_date"] > asof.isoformat():
                preparer.after += 1
                continue
            if jha["status"] == "withdrawn":
                preparer.withdrawn += 1
                continue
            if jha["status"] == "draft":
                preparer.draft += 1
            elif jha["status"] == "reviewed":
                preparer.reviewed += 1
            elif jha["status"] == "signed":
                preparer.signed += 1
            preparer.steps += int(jha["step_count"])
            preparer.sites.add(int(jha["site_id"]))
            prepared = str(jha["prepared_date"])
            if prepared >= preparer.latest_prepared:
                preparer.latest_prepared = prepared
                preparer.latest_id = str(jha["jha_id"])
                preparer.latest_pk = int(jha["id"])
            if asof is None:
                continue
            due = date.fromisoformat(str(jha["review_due_date"]))
            if due < asof:
                preparer.overdue += 1
                days = (asof - due).days
                if days > preparer.oldest_days:
                    preparer.oldest_days = days
                    preparer.oldest_id = str(jha["jha_id"])
                    preparer.oldest_pk = int(jha["id"])
                    preparer.oldest_due = due.isoformat()
            elif due == asof:
                preparer.due_today += 1
        return sorted(preparers.values(), key=lambda p: p.name)

    def _preparer_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Preparer board",
            href="/preparer-board",
        )

    def preparer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._preparer_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        preparers = self._preparer_board_rows(conn, asof)
        live = sum(p.live for p in preparers)
        signed = sum(p.signed for p in preparers)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Preparer board</h1>"
            "<p>Job hazard analyses per preparer, from the "
            "<a href='/jha'>job hazard analysis register</a>: live "
            "analyses by status, the ones past the review-due date "
            "entered for each analysis, and the signed share. No "
            "review period is assumed; create, step, review, sign, "
            "revise, withdraw, or restore an analysis on the JHA "
            "screens and the board moves.</p>"
        )
        summary = (
            f"<div class='card'><b>preparers: {len(preparers)}</b>"
            f" · live: {live}"
            f" · draft: {sum(p.draft for p in preparers)}"
            f" · reviewed: {sum(p.reviewed for p in preparers)}"
            f" · signed: {signed}"
            f" · withdrawn: {sum(p.withdrawn for p in preparers)}"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "analyses are overdue review or due that day; no "
                "date is assumed, and the signed share is "
                "undefined until then.</p>"
                + summary
                + " · signed share: undefined</div>"
                + form
                + self._preparer_board_table(preparers, None)
            )
            return self.html("Preparer board", body)
        summary += (
            f" · overdue review: {sum(p.overdue for p in preparers)}"
            f" · due today: {sum(p.due_today for p in preparers)}"
            f" · signed share: {_share(signed, live)}"
            f" · steps: {sum(p.steps for p in preparers)}"
            f" · prepared after as-of: "
            f"{sum(p.after for p in preparers)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/preparer-board.csv?asof="
            f"{quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._preparer_board_table(preparers, asof)
        )
        return self.html("Preparer board", body)

    def _preparer_board_table(
        self, preparers: list[_Preparer], asof: date | None
    ) -> str:
        rows = ""
        for preparer in preparers:
            name = esc(preparer.name) if preparer.name else "not recorded"
            apart = (
                f"{preparer.withdrawn} withdrawn · "
                f"{preparer.after} prepared after as-of"
            )
            if not preparer.live:
                rows += (
                    f"<tr><td>{name}</td>"
                    "<td>no live analysis</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{apart}</td></tr>"
                )
                continue
            oldest = ""
            if asof is not None and preparer.oldest_id:
                oldest = (
                    f" · oldest overdue "
                    f"<a href='/jha/{preparer.oldest_pk}'>"
                    f"{esc(preparer.oldest_id)}</a> "
                    f"due {preparer.oldest_due}, "
                    f"overdue {preparer.oldest_days} days"
                )
            review = ""
            if asof is not None:
                days = (asof - date.fromisoformat(preparer.latest_prepared)).days
                review = (
                    f"overdue review {preparer.overdue} · "
                    f"due today {preparer.due_today}{oldest} · "
                    f"latest live <a href='/jha/{preparer.latest_pk}'>"
                    f"{esc(preparer.latest_id)}</a> prepared "
                    f"{preparer.latest_prepared}, {days} days before"
                )
            share = (
                _share(preparer.signed, preparer.live)
                if asof is not None
                else "undefined"
            )
            rows += (
                f"<tr><td>{name}</td>"
                f"<td>{preparer.live} live · draft {preparer.draft} · "
                f"reviewed {preparer.reviewed} · "
                f"signed {preparer.signed} · "
                f"sites {len(preparer.sites)} · "
                f"steps {preparer.steps}</td>"
                f"<td>{review}</td>"
                f"<td>{share}</td>"
                f"<td>{apart}</td></tr>"
            )
        return (
            "<table><tr><th>Preparer</th><th>Analyses</th>"
            "<th>Review</th><th>Signed share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def preparer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._preparer_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        preparers = self._preparer_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "preparer",
                "live_analyses",
                "draft",
                "reviewed",
                "signed",
                "overdue_review",
                "due_today",
                "signed_share",
                "sites",
                "steps",
                "oldest_overdue_id",
                "oldest_overdue_due",
                "oldest_overdue_days",
                "latest_live_id",
                "latest_live_prepared",
                "withdrawn",
                "prepared_after_asof",
            ]
        )
        for preparer in preparers:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        asof.isoformat(),
                        preparer.name if preparer.name else "not recorded",
                        preparer.live,
                        preparer.draft,
                        preparer.reviewed,
                        preparer.signed,
                        preparer.overdue,
                        preparer.due_today,
                        _share(preparer.signed, preparer.live),
                        len(preparer.sites),
                        preparer.steps,
                        preparer.oldest_id,
                        preparer.oldest_due,
                        preparer.oldest_days if preparer.oldest_id else "",
                        preparer.latest_id,
                        preparer.latest_prepared,
                        preparer.withdrawn,
                        preparer.after,
                    ]
                ]
            )
        return self.download("preparer-board.csv", out.getvalue())
