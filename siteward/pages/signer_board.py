"""Signer board: job hazard analysis signings per signer.

A view over the JHA revision history, not a second register.
OSHA's job hazard analysis guidance says to review the
analysis and update it as the job changes (README, Job hazard
analyses); revising a signed analysis starts a new draft
revision that must be reviewed and signed again, so an
earlier signing is superseded, and no source sets a signer
quota or current-share target, so none is assumed here. The
board is read at an as-of date the manager enters and
nothing is preselected. Per signer as recorded (the actor on
each ``signed`` history event) it shows live signings (dated
by then, on analyses not withdrawn) split still current
(that revision is the signed revision standing now) and
superseded, the current share in Decimal and undefined when
there is no live signing, sites and analyses touched, the
latest live signing named, and the oldest still current
signing named with its days since signing. Signings on
withdrawn analyses and signings after the entered date are
counted apart and enter no live count; a signer with no live
signing by then is named. A signer recorded with a respelled
name (case or spacing) is the same signer, counted once under
the first recorded spelling. Signing, revising, withdrawing, or
restoring an analysis on the JHA screens moves the board.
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


class _Signer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.current = 0
        self.superseded = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.analyses: set[str] = set()
        self.latest_jha = ""
        self.latest_site = ""
        self.latest_date = ""
        self.oldest_current_jha = ""
        self.oldest_current_date = ""

    @property
    def share(self) -> str:
        return _share(self.current, self.live)


class SignerBoardMixin(BoardCommonMixin):
    def _signer_board_rows(self, conn: Connection, asof: date | None) -> list[_Signer]:
        people: dict[str, _Signer] = {}
        for row in conn.execute(
            "SELECT h.actor, h.event_date, h.revision, j.jha_id, "
            "j.status, j.revision AS standing_revision, "
            "s.name AS site_name "
            "FROM jha_history h "
            "JOIN job_hazard_analyses j ON j.id=h.jha_id "
            "JOIN sites s ON s.id=j.site_id "
            "WHERE h.event='signed' "
            "ORDER BY h.event_date, h.id"
        ):
            name = str(row["actor"] or "")
            person = people.get(identity_key(name))
            if person is None:
                person = _Signer(name)
                people[identity_key(name)] = person
            signed = str(row["event_date"] or "")[:10]
            if asof is not None and signed > asof.isoformat():
                person.after += 1
                continue
            if str(row["status"]) == "withdrawn":
                person.withdrawn += 1
                continue
            person.live += 1
            if str(row["status"]) == "signed" and int(row["revision"]) == int(
                row["standing_revision"]
            ):
                person.current += 1
                if not person.oldest_current_date:
                    person.oldest_current_jha = str(row["jha_id"])
                    person.oldest_current_date = signed
            else:
                person.superseded += 1
            person.sites.add(identity_key(str(row["site_name"])))
            person.analyses.add(identity_key(str(row["jha_id"])))
            person.latest_jha = str(row["jha_id"])
            person.latest_site = str(row["site_name"])
            person.latest_date = signed
        return list(people.values())

    def _signer_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Signer board",
            href="/signer-board",
        )

    def signer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._signer_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._signer_board_rows(conn, asof)
        live = sum(p.live for p in people)
        current = sum(p.current for p in people)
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
            "<h1>Signer board</h1>"
            "<p>Job hazard analysis signings per signer as "
            "recorded, from the <a href='/jha'>job hazard "
            "analyses</a> revision history: live signings by "
            "the date you enter split still current and "
            "superseded, sites and analyses touched, the latest "
            "live signing, and the oldest still current signing. "
            "No signer quota or current-share target is built "
            "in; the as-of date is yours to enter. Sign, revise, "
            "withdraw, or restore an analysis on the JHA "
            "screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(current, live)
        summary = (
            f"<div class='card'><b>signers: {len(people)}</b>"
            f" · live signings: {live}"
            f" · still current: {current}"
            f" · superseded: {superseded}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · current share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "signed an analysis by then; no date is assumed.</p>"
                + summary
                + form
                + self._signer_board_table(people, None)
            )
            return self.html("Signer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/signer-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._signer_board_table(people, asof)
        )
        return self.html("Signer board", body)

    def _signer_board_table(self, people: list[_Signer], asof: date | None) -> str:
        def counts(person: _Signer) -> str:
            return (
                f"{person.live} live signings · "
                f"{person.current} still current · "
                f"{person.superseded} superseded · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · "
                f"{len(person.sites)} sites · {len(person.analyses)} analyses"
            )

        return jha_person_board_table(
            "<table><tr><th>Signer</th><th>Signings</th>"
            "<th>Current share</th><th>Latest live signing</th></tr>",
            people,
            asof,
            counts,
            "no live signing by then",
            "still current",
            lambda person: (person.oldest_current_jha, person.oldest_current_date),
            "{} days",
        )

    def signer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._signer_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._signer_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "signer",
                "live_signings",
                "still_current",
                "superseded",
                "withdrawn",
                "after_asof",
                "current_share",
                "sites",
                "analyses",
                "latest_jha",
                "latest_site",
                "latest_date",
                "oldest_current_jha",
                "oldest_current_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.current,
                person.superseded,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.analyses),
                person.latest_jha,
                person.latest_site,
                person.latest_date,
                person.oldest_current_jha,
                person.oldest_current_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("signer-board.csv", out.getvalue())
