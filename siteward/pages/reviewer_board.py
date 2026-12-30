"""Reviewer board: job hazard analysis reviews per reviewer.

A view over the JHA review history, not a second register.
OSHA's job hazard analysis guidance is the source in
README, Job hazard analyses; a draft must be reviewed by a
named reviewer before sign-off, and no source sets a
reviewer quota or signed-share target, so none is assumed
here. The board is read at an as-of date the manager
enters and nothing is preselected. Per reviewer as recorded
(the actor on each ``reviewed`` history event) it shows live
reviews (dated by then, on analyses not withdrawn) split
signed (that review was signed by then) and awaiting
sign-off, the signed share in Decimal and undefined when
there is no live review, sites and analyses touched, the
latest live review named, and the oldest awaiting sign-off
named with its waiting days. Reviews on withdrawn
analyses and reviews after the entered date are counted
apart and enter no live count; a reviewer with no live
review by then is named. Reviewing, signing,
withdrawing, or restoring an analysis on the JHA screens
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
from .person_board_common import jha_person_board_table


class _Reviewer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.signed = 0
        self.awaiting = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.analyses: set[str] = set()
        self.latest_jha = ""
        self.latest_site = ""
        self.latest_date = ""
        self.oldest_open_jha = ""
        self.oldest_open_date = ""

    @property
    def share(self) -> str:
        return _share(self.signed, self.live)


class ReviewerBoardMixin(BoardCommonMixin):
    def _reviewer_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Reviewer]:
        people: dict[str, _Reviewer] = {}
        for row in conn.execute(
            "SELECT h.actor, h.event_date, h.revision, j.jha_id, "
            "j.status, s.name AS site_name, "
            "(SELECT MIN(h2.event_date) FROM jha_history h2 "
            "WHERE h2.jha_id=h.jha_id AND h2.event='signed' "
            "AND h2.revision=h.revision) AS signed_date "
            "FROM jha_history h "
            "JOIN job_hazard_analyses j ON j.id=h.jha_id "
            "JOIN sites s ON s.id=j.site_id "
            "WHERE h.event='reviewed' AND h.actor <> '' "
            "ORDER BY h.event_date, h.id"
        ):
            name = str(row["actor"])
            person = people.get(name)
            if person is None:
                person = _Reviewer(name)
                people[name] = person
            reviewed = str(row["event_date"])[:10]
            if asof is not None and reviewed > asof.isoformat():
                person.after += 1
                continue
            if str(row["status"]) == "withdrawn":
                person.withdrawn += 1
                continue
            person.live += 1
            signed = str(row["signed_date"] or "")[:10]
            if signed and (asof is None or signed <= asof.isoformat()):
                person.signed += 1
            else:
                person.awaiting += 1
                if not person.oldest_open_date:
                    person.oldest_open_jha = str(row["jha_id"])
                    person.oldest_open_date = reviewed
            person.sites.add(str(row["site_name"]))
            person.analyses.add(str(row["jha_id"]))
            person.latest_jha = str(row["jha_id"])
            person.latest_site = str(row["site_name"])
            person.latest_date = reviewed
        return list(people.values())

    def _reviewer_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Reviewer board",
            href="/reviewer-board",
        )

    def reviewer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._reviewer_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._reviewer_board_rows(conn, asof)
        live = sum(p.live for p in people)
        signed = sum(p.signed for p in people)
        awaiting = sum(p.awaiting for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Reviewer board</h1>"
            "<p>Job hazard analysis reviews per reviewer as "
            "recorded, from the <a href='/jha'>job hazard "
            "analyses</a> review history: live reviews by "
            "the date you enter split signed and awaiting "
            "sign-off, sites and analyses touched, the latest live "
            "review, and the oldest awaiting sign-off. No "
            "reviewer quota or signed-share target is built in; "
            "the as-of date is yours to enter. Review, "
            "sign, withdraw, or restore an analysis on the JHA "
            "screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(signed, live)
        summary = (
            f"<div class='card'><b>reviewers: {len(people)}</b>"
            f" · live reviews: {live}"
            f" · signed: {signed}"
            f" · awaiting sign-off: {awaiting}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · signed share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "reviewed an analysis by then; no date is assumed.</p>"
                + summary
                + form
                + self._reviewer_board_table(people, None)
            )
            return self.html("Reviewer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/reviewer-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._reviewer_board_table(people, asof)
        )
        return self.html("Reviewer board", body)

    def _reviewer_board_table(self, people: list[_Reviewer], asof: date | None) -> str:
        def counts(person: _Reviewer) -> str:
            return (
                f"{person.live} live reviews · "
                f"{person.signed} signed · "
                f"{person.awaiting} awaiting sign-off · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · "
                f"{len(person.sites)} sites · {len(person.analyses)} analyses"
            )

        return jha_person_board_table(
            "<table><tr><th>Reviewer</th><th>Reviews</th>"
            "<th>Signed-again share</th><th>Latest live review</th></tr>",
            people,
            asof,
            counts,
            "no live review by then",
            "awaiting sign-off",
            lambda person: (person.oldest_open_jha, person.oldest_open_date),
            "waiting {} days",
        )

    def reviewer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._reviewer_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._reviewer_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "reviewer",
                "live_reviews",
                "signed",
                "awaiting",
                "withdrawn",
                "after_asof",
                "signed_share",
                "sites",
                "analyses",
                "latest_jha",
                "latest_site",
                "latest_date",
                "oldest_open_jha",
                "oldest_open_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.signed,
                person.awaiting,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.analyses),
                person.latest_jha,
                person.latest_site,
                person.latest_date,
                person.oldest_open_jha,
                person.oldest_open_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("reviewer-board.csv", out.getvalue())
