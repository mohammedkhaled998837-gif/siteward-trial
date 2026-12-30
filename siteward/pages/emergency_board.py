"""Emergency board: live emergency card per site at a date.

A view over the emergency contacts register, not a second
register. 29 CFR 1926.35(b)(5) requires the emergency action plan
to state the preferred means of reporting fires and other
emergencies, (b)(6) the names or regular job titles of persons or
departments who can be contacted, and (b)(3) procedures to
account for all employees after evacuation
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35).
That text names no review interval, so each card carries the
interval the manager entered and the board is read at an as-of
date the manager enters; nothing is assumed or preselected.
Per site the board shows the live card verified by then, its
next review due (verified date plus the entered interval),
overdue / due today / in date, the not-overdue share in Decimal
(undefined when the site has no live card), live and withdrawn
contacts, and the oldest overdue card by id. Withdrawn cards
count apart and enter no live count; cards verified after the
entered date enter no count. Recording, re-verifying,
withdrawing, or restoring a card or contact on the emergency
screens moves the board.
"""

import csv
import io
from datetime import date, timedelta
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.overdue = 0
        self.due_today = 0
        self.in_date = 0
        self.contacts = 0
        self.withdrawn_contacts = 0
        self.withdrawn_cards = 0
        self.card_id = ""
        self.due = ""

    @property
    def share(self) -> str:
        return _share(self.due_today + self.in_date, self.live)


class EmergencyBoardMixin(BoardCommonMixin):
    def _emergency_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        cards: dict[int, _Site] = {}
        for row in conn.execute(
            "SELECT * FROM emergency_cards ORDER BY verified_date, id"
        ):
            if asof is not None and row["verified_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn_cards += 1
                continue
            site.live += 1
            cards[int(row["id"])] = site
            due = date.fromisoformat(row["verified_date"]) + timedelta(
                days=int(row["review_interval_days"])
            )
            if not site.due or due.isoformat() < site.due:
                site.due = due.isoformat()
                site.card_id = str(row["card_id"])
            if asof is not None:
                if due < asof:
                    site.overdue += 1
                elif due == asof:
                    site.due_today += 1
                else:
                    site.in_date += 1
        for row in conn.execute("SELECT * FROM emergency_contacts ORDER BY id"):
            site = cards.get(int(row["card_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn_contacts += 1
            else:
                site.contacts += 1
        return sorted(sites.values(), key=lambda s: s.name), after

    def _emergency_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Emergency board",
            href="/emergency-board",
        )

    def emergency_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._emergency_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._emergency_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn_cards for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Emergency board</h1>"
            "<p>Live emergency card per site, from the "
            "<a href='/emergency-card'>emergency contacts register</a>: "
            "the card verified by the date you enter, its next review "
            "due from the interval entered on the card, and its live "
            "contacts. No review interval is built in; the as-of date "
            "is yours to enter. Record, re-verify, withdraw, or "
            "restore a card or contact on the emergency screens and "
            "the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which cards "
                "are overdue for review then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · withdrawn cards: {withdrawn}</div>"
                + form
                + self._emergency_board_table(sites, None)
            )
            return self.html("Emergency board", body)
        with_card = sum(1 for s in sites if s.live)
        overdue = sum(s.overdue for s in sites)
        due_today = sum(s.due_today for s in sites)
        in_date = sum(s.in_date for s in sites)
        contacts = sum(s.contacts for s in sites)
        withdrawn_contacts = sum(s.withdrawn_contacts for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live card: {with_card}"
            f" · without live card: {len(sites) - with_card}"
            f" · live: {live}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · in date: {in_date}"
            f" · not-overdue share: {_share(due_today + in_date, live)}"
            f" · live contacts: {contacts}"
            f" · withdrawn contacts: {withdrawn_contacts}"
            f" · withdrawn cards: {withdrawn}"
            f" · verified after as-of: {after}</div>"
            + form
            + f"<p><a href='/emergency-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._emergency_board_table(sites, asof)
        )
        return self.html("Emergency board", body)

    def _emergency_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live card"
            elif asof is None:
                state = "live"
            elif site.overdue:
                state = "overdue for review"
            elif site.due_today:
                state = "due today"
            else:
                state = "in date"
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
                oldest = ""
            else:
                counts = (
                    f"{site.live} live · {site.overdue} overdue · "
                    f"{site.due_today} due today · {site.in_date} in date · "
                    f"{site.contacts} live contacts · "
                    f"{site.withdrawn_contacts} withdrawn contacts"
                )
                share = site.share
                if site.card_id and site.due:
                    due = date.fromisoformat(site.due)
                    age = (asof - due).days
                    label = f"{age} days overdue" if age > 0 else "due"
                    oldest = f"{esc(site.card_id)} ({esc(site.due)}, {label})"
                else:
                    oldest = ""
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td>"
                f"<td>{site.withdrawn_cards} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live cards</th><th>Not-overdue share</th>"
            "<th>Earliest due</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def emergency_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._emergency_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._emergency_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "overdue",
                "due_today",
                "in_date",
                "not_overdue_share",
                "live_contacts",
                "withdrawn_contacts",
                "earliest_card_id",
                "earliest_due",
                "days_overdue",
                "withdrawn_cards",
            ]
        )
        for site in sites:
            age = max(0, (asof - date.fromisoformat(site.due)).days) if site.due else ""
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.overdue,
                site.due_today,
                site.in_date,
                site.share,
                site.contacts,
                site.withdrawn_contacts,
                site.card_id,
                site.due,
                age,
                site.withdrawn_cards,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("emergency-board.csv", out.getvalue())
