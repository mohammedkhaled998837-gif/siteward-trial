"""Reviser board: job hazard analysis revisions per reviser.

A view over the JHA revision history, not a second register.
OSHA's job hazard analysis guidance says to review the
analysis and update it as the job changes (README, Job hazard
analyses); revising a signed analysis starts a new draft
revision that must be reviewed and signed again, and no
source sets a reviser quota or completion target, so none is
assumed here. The board is read at an as-of date the manager
enters and nothing is preselected. Per reviser as recorded
(the actor on each ``revised`` history event) it shows live
revisions (dated by then, on analyses not withdrawn) split
signed again (the new revision was signed by then) and still
open, the signed-again share in Decimal and undefined when
there is no live revision, sites and analyses touched, the
latest live revision named, and the oldest still open
revision named with its waiting days. Revisions on withdrawn
analyses and revisions after the entered date are counted
apart and enter no live count; a reviser with no live
revision by then is named. A reviser typed respelled (case
or spacing) is the same reviser and counts once under the
first recorded spelling. Revising, reviewing, signing,
withdrawing, or restoring an analysis on the JHA screens
moves the board.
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
from .person_board_common import jha_person_board_table


class _Reviser:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.signed_again = 0
        self.still_open = 0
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
        return _share(self.signed_again, self.live)


class ReviserBoardMixin(BoardCommonMixin):
    def _reviser_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Reviser]:
        people: dict[str, _Reviser] = {}
        for row in conn.execute(
            "SELECT h.actor, h.event_date, h.revision, j.jha_id, "
            "j.status, s.name AS site_name, "
            "(SELECT MIN(h2.event_date) FROM jha_history h2 "
            "WHERE h2.jha_id=h.jha_id AND h2.event='signed' "
            "AND h2.revision=h.revision+1) AS signed_date "
            "FROM jha_history h "
            "JOIN job_hazard_analyses j ON j.id=h.jha_id "
            "JOIN sites s ON s.id=j.site_id "
            "WHERE h.event='revised' AND h.actor <> '' "
            "ORDER BY h.event_date, h.id"
        ):
            name = str(row["actor"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Reviser(name)
                people[identity_key(name)] = person
            revised = str(row["event_date"])[:10]
            if asof is not None and revised > asof.isoformat():
                person.after += 1
                continue
            if str(row["status"]) == "withdrawn":
                person.withdrawn += 1
                continue
            person.live += 1
            signed = str(row["signed_date"] or "")[:10]
            if signed and (asof is None or signed <= asof.isoformat()):
                person.signed_again += 1
            else:
                person.still_open += 1
                if not person.oldest_open_date:
                    person.oldest_open_jha = str(row["jha_id"])
                    person.oldest_open_date = revised
            person.sites.add(identity_key(str(row["site_name"])))
            person.analyses.add(identity_key(str(row["jha_id"])))
            person.latest_jha = str(row["jha_id"])
            person.latest_site = str(row["site_name"])
            person.latest_date = revised
        return list(people.values())

    def _reviser_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Reviser board",
            href="/reviser-board",
        )

    def reviser_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._reviser_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._reviser_board_rows(conn, asof)
        live = sum(p.live for p in people)
        signed_again = sum(p.signed_again for p in people)
        still_open = sum(p.still_open for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Reviser board</h1>"
            "<p>Job hazard analysis revisions per reviser as "
            "recorded, from the <a href='/jha'>job hazard "
            "analyses</a> revision history: live revisions by "
            "the date you enter split signed again and still "
            "open, sites and analyses touched, the latest live "
            "revision, and the oldest still open revision. No "
            "reviser quota or completion target is built in; "
            "the as-of date is yours to enter. Revise, review, "
            "sign, withdraw, or restore an analysis on the JHA "
            "screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(signed_again, live)
        summary = (
            f"<div class='card'><b>revisers: {len(people)}</b>"
            f" · live revisions: {live}"
            f" · signed again: {signed_again}"
            f" · still open: {still_open}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · signed-again share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "revised an analysis by then; no date is assumed.</p>"
                + summary
                + form
                + self._reviser_board_table(people, None)
            )
            return self.html("Reviser board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/reviser-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._reviser_board_table(people, asof)
        )
        return self.html("Reviser board", body)

    def _reviser_board_table(self, people: list[_Reviser], asof: date | None) -> str:
        def counts(person: _Reviser) -> str:
            return (
                f"{person.live} live revisions · "
                f"{person.signed_again} signed again · "
                f"{person.still_open} still open · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · "
                f"{len(person.sites)} sites · {len(person.analyses)} analyses"
            )

        return jha_person_board_table(
            "<table><tr><th>Reviser</th><th>Revisions</th>"
            "<th>Signed-again share</th><th>Latest live revision</th></tr>",
            people,
            asof,
            counts,
            "no live revision by then",
            "still open",
            lambda person: (person.oldest_open_jha, person.oldest_open_date),
            "waiting {} days",
        )

    def reviser_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._reviser_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._reviser_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "reviser",
                "live_revisions",
                "signed_again",
                "still_open",
                "withdrawn",
                "after_asof",
                "signed_again_share",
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
                person.signed_again,
                person.still_open,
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
        return self.download("reviser-board.csv", out.getvalue())
