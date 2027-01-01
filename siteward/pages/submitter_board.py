"""Submitter board: submitted inspection rounds per submitter.

A view over the inspection rounds register, not a second
register. 29 CFR 1926.20(b)(2) requires programs to provide
for frequent and regular inspections of the job sites,
materials, and equipment to be made by competent persons
designated by the employers (README, Inspection plan); that
text sets no review deadline and no submitter quota, so none
is assumed here. The board is read at an as-of date the
manager enters and nothing is preselected. Per submitter as
recorded it shows live submissions (submitted by then and
not withdrawn) split awaiting review / returned / superseded,
the returned share in Decimal and undefined when there is no
live submission, sites and areas touched, the latest live
submission named, and the oldest awaiting submission named
with its waiting days. Withdrawn submissions and submissions
after the entered date are counted apart and enter no live
count; a submitter with no live submission by then is named.
Submitting, returning, recalling a return, resubmitting, or
withdrawing a round on the inspections screens moves the
board.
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


class _Submitter:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.awaiting = 0
        self.returned = 0
        self.superseded = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.areas: set[str] = set()
        self.latest_area = ""
        self.latest_site = ""
        self.latest_date = ""
        self.oldest_awaiting_area = ""
        self.oldest_awaiting_date = ""

    @property
    def share(self) -> str:
        return _share(self.returned, self.live)


class SubmitterBoardMixin(BoardCommonMixin):
    def _submitter_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Submitter]:
        people: dict[str, _Submitter] = {}
        for row in conn.execute(
            "SELECT i.*, s.name AS site_name FROM inspections i "
            "JOIN sites s ON s.id=i.site_id "
            "WHERE i.submitted_by <> '' "
            "ORDER BY i.submitted_date, i.id"
        ):
            name = str(row["submitted_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Submitter(name)
                people[identity_key(name)] = person
            submitted = str(row["submitted_date"])[:10]
            if asof is not None and submitted > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            status = str(row["review_status"])
            if status == "returned":
                person.returned += 1
            elif status == "superseded":
                person.superseded += 1
            else:
                person.awaiting += 1
                if not person.oldest_awaiting_date:
                    person.oldest_awaiting_area = str(row["area"])
                    person.oldest_awaiting_date = submitted
            person.sites.add(identity_key(str(row["site_name"])))
            person.areas.add(identity_key(str(row["area"])))
            person.latest_area = str(row["area"])
            person.latest_site = str(row["site_name"])
            person.latest_date = submitted
        return list(people.values())

    def _submitter_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Submitter board",
            href="/submitter-board",
        )

    def submitter_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._submitter_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._submitter_board_rows(conn, asof)
        live = sum(p.live for p in people)
        awaiting = sum(p.awaiting for p in people)
        returned = sum(p.returned for p in people)
        superseded = sum(p.superseded for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Submitter board</h1>"
            "<p>Submitted inspection rounds per submitter as "
            "recorded, from the <a href='/inspections'>inspections "
            "register</a>: live submissions by the date you "
            "enter split awaiting review, returned, and "
            "superseded, sites and areas touched, the latest "
            "live submission, and the oldest awaiting one. No "
            "review deadline or submitter quota is built in; "
            "the as-of date is yours to enter. Submit, return, "
            "recall a return, resubmit, or withdraw a round on "
            "the inspections screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(returned, live)
        summary = (
            f"<div class='card'><b>submitters: {len(people)}</b>"
            f" · live submissions: {live}"
            f" · awaiting review: {awaiting}"
            f" · returned: {returned}"
            f" · superseded: {superseded}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · returned share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "submitted by then; no date is assumed.</p>"
                + summary
                + form
                + self._submitter_board_table(people, None)
            )
            return self.html("Submitter board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/submitter-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._submitter_board_table(people, asof)
        )
        return self.html("Submitter board", body)

    def _submitter_board_table(
        self, people: list[_Submitter], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live submissions · "
                f"{person.awaiting} awaiting review · "
                f"{person.returned} returned · "
                f"{person.superseded} superseded · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · "
                f"{len(person.sites)} sites · {len(person.areas)} areas"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_date and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_area)} at {esc(person.latest_site)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_date:
                latest = (
                    f"{esc(person.latest_area)} at {esc(person.latest_site)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live submission by then"
            if person.oldest_awaiting_date and asof is not None:
                waiting = (asof - date.fromisoformat(person.oldest_awaiting_date)).days
                latest += (
                    f"; oldest awaiting {esc(person.oldest_awaiting_area)} "
                    f"since {esc(person.oldest_awaiting_date)}, "
                    f"waiting {waiting} days"
                )
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Submitter</th><th>Submissions</th>"
            "<th>Returned share</th><th>Latest live submission</th></tr>"
            + rows
            + "</table>"
        )

    def submitter_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._submitter_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._submitter_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "submitter",
                "live_submissions",
                "awaiting_review",
                "returned",
                "superseded",
                "withdrawn",
                "after_asof",
                "returned_share",
                "sites",
                "areas",
                "latest_area",
                "latest_site",
                "latest_date",
                "oldest_awaiting_area",
                "oldest_awaiting_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.awaiting,
                person.returned,
                person.superseded,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.areas),
                person.latest_area,
                person.latest_site,
                person.latest_date,
                person.oldest_awaiting_area,
                person.oldest_awaiting_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("submitter-board.csv", out.getvalue())
