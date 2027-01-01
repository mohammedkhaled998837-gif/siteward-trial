"""Organisation board: visitor inductions per organisation.

A view over the visitor induction records, not a second
register. 29 CFR 1926.21(b)(2) requires the employer to
instruct each employee in the recognition and avoidance of
unsafe conditions (README, Visitor inductions); no federal
rule sets a visitor induction form, an escort rule, or a
validity period, so no validity period, organisation quota,
or share target is assumed here. The board is read at an
as-of date the manager enters and nothing is preselected.
Per organisation as recorded it shows live inductions by
then (induction date on or before it, not withdrawn) split
pending acknowledgement, expired, expires today, and in
date by the same state rule as the induction board (valid
through is the induction date plus the entered validity
days), escorted and unescorted as chosen, the in-date share
in Decimal and undefined when there is no live induction,
visitors, sites, hosts and inductors touched, the latest
live induction named, and the oldest pending one named.
Records after the entered date and withdrawn records are
counted apart in that precedence and enter no live count;
an organisation with no live induction by then is named,
and an empty organisation reads not recorded. Recording,
correcting, withdrawing, or restoring a record on the
visitor inductions screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _organisation_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell
from .induction_board import board_state


class _Organisation:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.pending = 0
        self.expired = 0
        self.expires_today = 0
        self.in_date = 0
        self.escorted = 0
        self.unescorted = 0
        self.withdrawn = 0
        self.after = 0
        self.visitors: set[str] = set()
        self.sites: set[str] = set()
        self.hosts: set[str] = set()
        self.inductors: set[str] = set()
        self.latest_id = ""
        self.latest_state = ""
        self.latest_date = ""
        self.oldest_pending_id = ""
        self.oldest_pending_date = ""

    @property
    def share(self) -> str:
        return _organisation_share(self.in_date + self.expires_today, self.live)


class OrganisationBoardMixin(BoardCommonMixin):
    def _organisation_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Organisation]:
        orgs: dict[str, _Organisation] = {}
        for row in conn.execute(
            "SELECT v.*, s.name AS site_name FROM visitor_inductions v "
            "JOIN sites s ON s.id=v.site_id "
            "ORDER BY v.induction_date, v.id"
        ):
            name = str(row["organisation"])
            # One organisation respelled with different case or
            # spacing is the same row; first spelling stays its name.
            org = orgs.get(identity_key(name))
            if org is None:
                org = _Organisation(name)
                orgs[identity_key(name)] = org
            day = str(row["induction_date"])[:10]
            if asof is not None and day > asof.isoformat():
                org.after += 1
                continue
            if row["withdrawn"]:
                org.withdrawn += 1
                continue
            org.live += 1
            state = (
                board_state(row, asof)
                if asof is not None
                else "pending acknowledgement"
                if row["acknowledgement"] != "acknowledged"
                else "in date"
            )
            if state == "pending acknowledgement":
                org.pending += 1
                if not org.oldest_pending_id:
                    org.oldest_pending_id = str(row["induction_id"])
                    org.oldest_pending_date = day
            elif state == "expired":
                org.expired += 1
            elif state == "expires today":
                org.expires_today += 1
            else:
                org.in_date += 1
            if row["escort"] == "escorted":
                org.escorted += 1
            elif row["escort"] == "unescorted":
                org.unescorted += 1
            org.visitors.add(identity_key(str(row["visitor_name"])))
            org.sites.add(identity_key(str(row["site_name"])))
            org.hosts.add(identity_key(str(row["host_name"])))
            org.inductors.add(identity_key(str(row["inductor"])))
            org.latest_id = str(row["induction_id"])
            org.latest_state = state
            org.latest_date = day
        return list(orgs.values())

    def _organisation_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Organisation board",
            href="/organisation-board",
        )

    def organisation_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._organisation_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        orgs = self._organisation_rows(conn, asof)
        live = sum(o.live for o in orgs)
        pending = sum(o.pending for o in orgs)
        expired = sum(o.expired for o in orgs)
        expires_today = sum(o.expires_today for o in orgs)
        in_date = sum(o.in_date for o in orgs)
        escorted = sum(o.escorted for o in orgs)
        unescorted = sum(o.unescorted for o in orgs)
        withdrawn = sum(o.withdrawn for o in orgs)
        after = sum(o.after for o in orgs)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Organisation board</h1>"
            "<p>Visitor inductions per organisation as recorded, "
            "from the <a href='/visitor-inductions'>visitor "
            "induction records</a>: live inductions by the date "
            "you enter, split pending acknowledgement, expired, "
            "expires today, and in date against the validity "
            "entered for each visitor, escorted and unescorted "
            "as chosen, visitors, sites, hosts and inductors "
            "touched, the latest live induction, and the oldest "
            "pending one. No validity period, organisation "
            "quota, or share target is built in; the as-of date "
            "is yours to enter. Record, correct, withdraw, or "
            "restore a record on the visitor inductions screen "
            "and the board moves.</p>"
        )
        share = (
            "undefined"
            if asof is None
            else _organisation_share(in_date + expires_today, live)
        )
        summary = (
            f"<div class='card'><b>organisations: {len(orgs)}</b>"
            f" · live inductions: {live}"
            f" · pending acknowledgement: {pending}"
            f" · expired: {expired}"
            f" · expires today: {expires_today}"
            f" · in date: {in_date}"
            f" · in-date share: {share}"
            f" · escorted: {escorted}"
            f" · unescorted: {unescorted}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "organisations had inductions by then; no date "
                "is assumed.</p>"
                + summary
                + form
                + self._organisation_table(orgs, None)
            )
            return self.html("Organisation board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/organisation-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._organisation_table(orgs, asof)
        )
        return self.html("Organisation board", body)

    def _organisation_table(self, orgs: list[_Organisation], asof: date | None) -> str:
        rows = ""
        for org in orgs:
            counts = (
                f"{org.live} live · {org.pending} pending "
                f"acknowledgement · {org.expired} expired · "
                f"{org.expires_today} expires today · "
                f"{org.in_date} in date · {org.escorted} escorted · "
                f"{org.unescorted} unescorted · "
                f"{org.withdrawn} withdrawn · "
                f"{org.after} after as-of · {len(org.visitors)} visitors · "
                f"{len(org.sites)} sites · {len(org.hosts)} hosts · "
                f"{len(org.inductors)} inductors"
            )
            share = "undefined" if asof is None else org.share
            if org.latest_id and asof is not None:
                days = (asof - date.fromisoformat(org.latest_date)).days
                latest = (
                    f"{esc(org.latest_id)} {esc(org.latest_state)} on "
                    f"{esc(org.latest_date)}, {days} days before"
                )
                if org.oldest_pending_id:
                    waiting = (asof - date.fromisoformat(org.oldest_pending_date)).days
                    latest += (
                        f"; oldest pending {esc(org.oldest_pending_id)} "
                        f"waiting {waiting} days"
                    )
            elif org.latest_id:
                latest = (
                    f"{esc(org.latest_id)} {esc(org.latest_state)} on "
                    f"{esc(org.latest_date)}"
                )
            else:
                latest = "no live induction by then"
            rows += (
                f"<tr><td>{esc(org.name) if org.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Organisation</th><th>Inductions</th>"
            "<th>In-date share</th><th>Latest live induction</th></tr>"
            + rows
            + "</table>"
        )

    def organisation_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._organisation_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        orgs = self._organisation_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "organisation",
                "live_inductions",
                "pending_acknowledgement",
                "expired",
                "expires_today",
                "in_date",
                "escorted",
                "unescorted",
                "withdrawn",
                "after_asof",
                "in_date_share",
                "visitors",
                "sites",
                "hosts",
                "inductors",
                "latest_induction",
                "latest_state",
                "latest_date",
                "oldest_pending",
                "oldest_pending_date",
            ]
        )
        for org in orgs:
            values: list[object] = [
                asof.isoformat(),
                org.name if org.name else "not recorded",
                org.live,
                org.pending,
                org.expired,
                org.expires_today,
                org.in_date,
                org.escorted,
                org.unescorted,
                org.withdrawn,
                org.after,
                org.share,
                len(org.visitors),
                len(org.sites),
                len(org.hosts),
                len(org.inductors),
                org.latest_id,
                org.latest_state,
                org.latest_date,
                org.oldest_pending_id,
                org.oldest_pending_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("organisation-board.csv", out.getvalue())
