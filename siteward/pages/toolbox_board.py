"""Toolbox board: talks per site at an entered date and cadence.

A view over the toolbox talk register, not a second register.
29 CFR 1926.21(b)(2) requires the employer to instruct each
employee in the recognition and avoidance of unsafe conditions
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21);
it sets no talk frequency, duration or topic, so the cadence in
days stays the one the manager enters and the board is read at a
date the manager enters; nothing is assumed or preselected. Per
site the board counts live talks held by the entered date, the
latest talk and how many days ago it was, the next due date
(latest plus the entered cadence) and whether it is overdue, due
today, or in date, and attendance present/expected/missing across
the live talks with the attendance share in Decimal (undefined
when nobody was expected). A site with no live talk by then is
named. Withdrawn talks are counted apart and enter no live count,
and talks dated after the entered date enter no count. Recording,
correcting, withdrawing, or restoring a talk on the toolbox
screens moves the board.
"""

import csv
import io
from datetime import date, timedelta
from urllib.parse import quote

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.withdrawn = 0
        self.present = 0
        self.expected = 0
        self.latest_date = ""
        self.latest_topic = ""

    @property
    def missing(self) -> int:
        return self.expected - self.present

    @property
    def share(self) -> str:
        return _share(self.present, self.expected)

    def next_due(self, cadence: int | None) -> str:
        if cadence is None or not self.latest_date:
            return ""
        return (
            date.fromisoformat(self.latest_date) + timedelta(days=cadence)
        ).isoformat()

    def state(self, asof: date | None, cadence: int | None) -> str:
        if asof is None:
            return "live" if self.live else "no talk"
        if not self.live:
            return "no talk"
        due = self.next_due(cadence)
        if not due:
            return "cadence not entered"
        if due < asof.isoformat():
            days = (asof - date.fromisoformat(due)).days
            return f"overdue, {days} days"
        if due == asof.isoformat():
            return "due today"
        return "in date"


class ToolboxBoardMixin(PageMixin):
    def _toolbox_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        rows = conn.execute(
            "SELECT t.*, "
            "(SELECT COUNT(*) FROM toolbox_attendance a "
            "WHERE a.talk_id=t.id) AS expected, "
            "(SELECT COUNT(*) FROM toolbox_attendance a "
            "WHERE a.talk_id=t.id AND a.present=1) AS present "
            "FROM toolbox_talks t ORDER BY t.talk_date, t.id"
        ).fetchall()
        for row in rows:
            if asof is not None and row["talk_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            site.present += int(row["present"])
            site.expected += int(row["expected"])
            if row["talk_date"] >= site.latest_date:
                site.latest_date = str(row["talk_date"])
                site.latest_topic = str(row["topic"])
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _toolbox_board_params(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, int | None, Response | None]:
        def bad(message: str) -> Response:
            body = (
                self.errors_block([message])
                + "<p><a href='/toolbox-board'>Toolbox board</a></p>"
            )
            return self.html("Toolbox board", body)

        text = q.get("asof", "").strip()
        asof: date | None = None
        if not text:
            if csv_export:
                return (
                    None,
                    None,
                    bad(
                        "asof is empty; enter the as-of date "
                        "(YYYY-MM-DD) the board CSV is read at — it "
                        "is named in every row."
                    ),
                )
        elif not self.valid_date(text):
            return (
                None,
                None,
                bad(
                    f"asof '{text}' is not a valid YYYY-MM-DD date; "
                    "enter the date to read the board at. "
                    "No counts are shown for it."
                ),
            )
        else:
            asof = date.fromisoformat(text)
        cadence_text = q.get("cadence_days", "").strip()
        cadence: int | None = None
        if cadence_text:
            if not cadence_text.isdigit() or int(cadence_text) < 1:
                return (
                    None,
                    None,
                    bad(
                        f"cadence_days '{cadence_text}' is not a "
                        "whole number of days of 1 or more; enter "
                        "the cadence between talks you work to. "
                        "No counts are shown for it."
                    ),
                )
            cadence = int(cadence_text)
        return asof, cadence, None

    def toolbox_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, cadence, bad = self._toolbox_board_params(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._toolbox_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<label>Cadence in days between talks</label>"
            f"<input name='cadence_days' value='{esc(q.get('cadence_days', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Toolbox board</h1>"
            "<p>Toolbox talks per site, from the "
            "<a href='/toolbox'>toolbox talk register</a>: the "
            "latest talk by the date you enter, the next due date "
            "by the cadence in days you enter, and attendance "
            "across the live talks. No frequency is assumed; "
            "record, correct, withdraw, or restore a talk on the "
            "toolbox screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date and the cadence "
                "in days to read which sites are overdue, due "
                "today, or in date; no date or cadence is "
                "assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live talks: {live}"
                f" · withdrawn: {withdrawn}"
                " · attendance share: undefined</div>"
                + form
                + self._toolbox_board_table(sites, None, cadence)
            )
            return self.html("Toolbox board", body)
        with_talk = sum(1 for s in sites if s.live)
        overdue = sum(1 for s in sites if s.state(asof, cadence).startswith("overdue"))
        due_today = sum(1 for s in sites if s.state(asof, cadence) == "due today")
        in_date = sum(1 for s in sites if s.state(asof, cadence) == "in date")
        present = sum(s.present for s in sites)
        expected = sum(s.expected for s in sites)
        csv_link = f"/toolbox-board.csv?asof={quote(asof.isoformat())}"
        if cadence is not None:
            csv_link += f"&amp;cadence_days={cadence}"
        body = (
            intro
            + f"<p>As of {asof.isoformat()}"
            + (f", cadence {cadence} days." if cadence is not None else ".")
            + "</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with talk: {with_talk}"
            f" · without talk: {len(sites) - with_talk}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · in date: {in_date}"
            f" · live talks: {live}"
            f" · present: {present}"
            f" · expected: {expected}"
            f" · missing: {expected - present}"
            f" · attendance share: {_share(present, expected)}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
            + form
            + f"<p><a href='{csv_link}'>Download board CSV</a></p>"
            + self._toolbox_board_table(sites, asof, cadence)
        )
        return self.html("Toolbox board", body)

    def _toolbox_board_table(
        self, sites: list[_Site], asof: date | None, cadence: int | None
    ) -> str:
        rows = ""
        for site in sites:
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
                days_ago = ""
            else:
                counts = (
                    f"{site.live} live · present {site.present} of "
                    f"{site.expected} · missing {site.missing}"
                )
                share = site.share
                days_ago = (
                    str((asof - date.fromisoformat(site.latest_date)).days)
                    if site.latest_date
                    else ""
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(site.state(asof, cadence))}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(site.latest_date)}</td>"
                f"<td>{esc(site.latest_topic)}</td>"
                f"<td>{days_ago}</td>"
                f"<td>{esc(site.next_due(cadence))}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Talks</th><th>Attendance share</th>"
            "<th>Latest talk</th><th>Latest topic</th>"
            "<th>Days since latest</th><th>Next due</th>"
            "<th>Closed</th></tr>" + rows + "</table>"
        )

    def toolbox_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, cadence, bad = self._toolbox_board_params(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._toolbox_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "cadence_days",
                "site",
                "state",
                "live_talks",
                "present",
                "expected",
                "missing",
                "attendance_share",
                "latest_talk",
                "latest_topic",
                "days_since_latest",
                "next_due",
                "withdrawn",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                cadence if cadence is not None else "",
                site.name,
                site.state(asof, cadence),
                site.live,
                site.present,
                site.expected,
                site.missing,
                site.share,
                site.latest_date,
                site.latest_topic,
                (asof - date.fromisoformat(site.latest_date)).days
                if site.latest_date
                else "",
                site.next_due(cadence),
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("toolbox-board.csv", out.getvalue())
