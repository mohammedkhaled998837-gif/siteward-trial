"""Inductor board: visitor inductions per inductor.

A view over the visitor induction records, not a second
register. 29 CFR 1926.21(b)(2) requires the employer to
instruct each employee in the recognition and avoidance of
unsafe conditions (README, Visitor inductions); no federal
rule sets a visitor induction form or a validity period, so
no validity period, inductor quota, or share target is
assumed here. The board is read at an as-of date the manager
enters and nothing is preselected. Per inductor as recorded
it shows live inductions by then (induction date on or
before it, not withdrawn) split pending acknowledgement,
expired, expires today, and in date by the same state rule
as the induction board (valid through is the induction date
plus the entered validity days), the in-date share in
Decimal and undefined when there is no live induction,
visitors, sites and hosts touched, the latest live induction
named, and the oldest pending one named. Withdrawn records
and records after the entered date are counted apart in that
precedence and enter no live count; an inductor with no live
induction by then is named, and an empty inductor reads not
recorded. Recording, correcting, withdrawing, or restoring a
record on the visitor inductions screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _inductor_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell
from .induction_board import board_state


class _Inductor:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.pending = 0
        self.expired = 0
        self.expires_today = 0
        self.in_date = 0
        self.withdrawn = 0
        self.after = 0
        self.visitors: set[str] = set()
        self.sites: set[str] = set()
        self.hosts: set[str] = set()
        self.latest_id = ""
        self.latest_state = ""
        self.latest_date = ""
        self.oldest_pending_id = ""
        self.oldest_pending_date = ""

    @property
    def share(self) -> str:
        return _inductor_share(self.in_date + self.expires_today, self.live)


class InductorBoardMixin(BoardCommonMixin):
    def _inductor_rows(self, conn: Connection, asof: date | None) -> list[_Inductor]:
        people: dict[str, _Inductor] = {}
        for row in conn.execute(
            "SELECT v.*, s.name AS site_name FROM visitor_inductions v "
            "JOIN sites s ON s.id=v.site_id "
            "ORDER BY v.induction_date, v.id"
        ):
            name = str(row["inductor"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Inductor(name)
                people[identity_key(name)] = person
            day = str(row["induction_date"])[:10]
            if asof is not None and day > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            state = (
                board_state(row, asof)
                if asof is not None
                else "pending acknowledgement"
                if row["acknowledgement"] != "acknowledged"
                else "in date"
            )
            if state == "pending acknowledgement":
                person.pending += 1
                if not person.oldest_pending_id:
                    person.oldest_pending_id = str(row["induction_id"])
                    person.oldest_pending_date = day
            elif state == "expired":
                person.expired += 1
            elif state == "expires today":
                person.expires_today += 1
            else:
                person.in_date += 1
            person.visitors.add(identity_key(str(row["visitor_name"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.hosts.add(identity_key(str(row["host_name"])))
            person.latest_id = str(row["induction_id"])
            person.latest_state = state
            person.latest_date = day
        return list(people.values())

    def _inductor_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Inductor board",
            href="/inductor-board",
        )

    def inductor_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._inductor_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._inductor_rows(conn, asof)
        live = sum(p.live for p in people)
        pending = sum(p.pending for p in people)
        expired = sum(p.expired for p in people)
        expires_today = sum(p.expires_today for p in people)
        in_date = sum(p.in_date for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Inductor board</h1>"
            "<p>Visitor inductions per inductor as recorded, "
            "from the <a href='/visitor-inductions'>visitor "
            "induction records</a>: live inductions by the date "
            "you enter, split pending acknowledgement, expired, "
            "expires today, and in date against the validity "
            "entered for each visitor, visitors, sites and hosts "
            "touched, the latest live induction, and the oldest "
            "pending one. No validity period, inductor quota, or "
            "share target is built in; the as-of date is yours "
            "to enter. Record, correct, withdraw, or restore a "
            "record on the visitor inductions screen and the "
            "board moves.</p>"
        )
        share = (
            "undefined"
            if asof is None
            else _inductor_share(in_date + expires_today, live)
        )
        summary = (
            f"<div class='card'><b>inductors: {len(people)}</b>"
            f" · live inductions: {live}"
            f" · pending acknowledgement: {pending}"
            f" · expired: {expired}"
            f" · expires today: {expires_today}"
            f" · in date: {in_date}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · in-date share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "given inductions by then; no date is assumed.</p>"
                + summary
                + form
                + self._inductor_table(people, None)
            )
            return self.html("Inductor board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/inductor-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._inductor_table(people, asof)
        )
        return self.html("Inductor board", body)

    def _inductor_table(self, people: list[_Inductor], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.pending} pending "
                f"acknowledgement · {person.expired} expired · "
                f"{person.expires_today} expires today · "
                f"{person.in_date} in date · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.visitors)} visitors · "
                f"{len(person.sites)} sites · {len(person.hosts)} hosts"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_id and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_id)} {esc(person.latest_state)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
                if person.oldest_pending_id:
                    waiting = (
                        asof - date.fromisoformat(person.oldest_pending_date)
                    ).days
                    latest += (
                        f"; oldest pending {esc(person.oldest_pending_id)} "
                        f"waiting {waiting} days"
                    )
            elif person.latest_id:
                latest = (
                    f"{esc(person.latest_id)} {esc(person.latest_state)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live induction by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Inductor</th><th>Inductions</th>"
            "<th>In-date share</th><th>Latest live induction</th></tr>"
            + rows
            + "</table>"
        )

    def inductor_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._inductor_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._inductor_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "inductor",
                "live_inductions",
                "pending_acknowledgement",
                "expired",
                "expires_today",
                "in_date",
                "withdrawn",
                "after_asof",
                "in_date_share",
                "visitors",
                "sites",
                "hosts",
                "latest_induction",
                "latest_state",
                "latest_date",
                "oldest_pending",
                "oldest_pending_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.pending,
                person.expired,
                person.expires_today,
                person.in_date,
                person.withdrawn,
                person.after,
                person.share,
                len(person.visitors),
                len(person.sites),
                len(person.hosts),
                person.latest_id,
                person.latest_state,
                person.latest_date,
                person.oldest_pending_id,
                person.oldest_pending_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("inductor-board.csv", out.getvalue())
