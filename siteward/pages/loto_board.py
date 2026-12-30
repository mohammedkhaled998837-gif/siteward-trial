"""Lockout/tagout board: what is still locked, per site, at a moment.

A view over the lockout/tagout register, not a second register.
29 CFR 1926.417 requires deenergized equipment or circuits to be
rendered inoperative with tags at all points where they can be
energized, and tags to identify plainly the equipment or circuits
being worked on
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.417).
Neither that text nor 29 CFR 1910.147 sets a lock duration, so
the board invents none: it is read at an as-of moment the manager
enters, never from a hidden clock, and a lock's age is that
moment minus the applied moment entered on the register. Per
site the board counts entries still locked at the moment,
released by then, withdrawn (counted apart, in no state), and
applied after the moment (apart, in no count); it names the
oldest still-locked lock with its age in minutes and who applied
it, and the released share of live entries applied by then in
Decimal, undefined when none were. Sites with nothing still
locked are named, never hidden. Recording, releasing, reopening,
withdrawing, or restoring an entry on the register screens moves
the board.
"""

import csv
import io
from datetime import datetime
from urllib.parse import quote

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .loto_actions import _FMT, _moment


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.still = 0
        self.released = 0
        self.withdrawn = 0
        self.after = 0
        self.oldest: Row | None = None
        self.oldest_age = 0

    @property
    def live(self) -> int:
        return self.still + self.released


class LotoBoardMixin(PageMixin):
    def _loto_board_sites(self, conn: Connection, as_of: datetime) -> list[_Site]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        entries = conn.execute(
            "SELECT * FROM loto_entries ORDER BY applied_at, id"
        ).fetchall()
        for entry in entries:
            site = sites.get(int(entry["site_id"]))
            if site is None:
                continue
            applied = _moment(entry["applied_at"])
            if applied is None or applied > as_of:
                site.after += 1
                continue
            if entry["withdrawn"]:
                site.withdrawn += 1
                continue
            released = _moment(entry["released_at"]) if entry["released_at"] else None
            if released is not None and released <= as_of:
                site.released += 1
                continue
            site.still += 1
            age = int((as_of - applied).total_seconds() // 60)
            if site.oldest is None or age > site.oldest_age:
                site.oldest = entry
                site.oldest_age = age
        return sorted(sites.values(), key=lambda s: s.name)

    def _loto_board_as_of(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[datetime | None, Response | None]:
        text = q.get("as_of", "").strip()
        if not text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "as_of is empty; enter the as-of moment "
                                "(YYYY-MM-DD HH:MM) the board CSV is read "
                                "at — it is named in every row."
                            )
                        ]
                    )
                    + "<p><a href='/loto-board'>Lockout/tagout board</a></p>"
                )
                return None, self.html("Lockout/tagout board", body)
            return None, None
        as_of = _moment(text)
        if as_of is None:
            body = (
                self.errors_block(
                    [
                        (
                            f"as_of '{text}' is not a valid YYYY-MM-DD HH:MM "
                            "moment; enter the moment to read the board at. "
                            "No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/loto-board'>Lockout/tagout board</a></p>"
            )
            return None, self.html("Lockout/tagout board", body)
        return as_of, None

    def loto_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._loto_board_as_of(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD HH:MM)</label>"
            f"<input name='as_of' value='{esc(q.get('as_of', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Lockout/tagout board</h1>"
            "<p>What is still locked per site, from the "
            "<a href='/loto'>lockout/tagout register</a>: still "
            "locked, released by then, withdrawn counted apart, "
            "and entries applied after the moment in no count, "
            "with the oldest still-locked lock and its age. No "
            "lock duration is assumed; record, release, reopen, "
            "withdraw, or restore an entry on the register "
            "screens and the board moves.</p>"
        )
        if as_of is None:
            body = (
                intro + "<p>Enter the as-of moment to read what is "
                "still locked then; no moment is assumed.</p>" + form
            )
            return self.html("Lockout/tagout board", body)
        sites = self._loto_board_sites(conn, as_of)
        with_still = sum(1 for s in sites if s.still)
        body = (
            intro + f"<p>As of {as_of.strftime(_FMT)}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with still locked: {with_still}"
            f" · nothing still locked: {len(sites) - with_still}"
            f" · still locked: {sum(s.still for s in sites)}"
            f" · released: {sum(s.released for s in sites)}"
            f" · withdrawn: {sum(s.withdrawn for s in sites)}"
            f" · after the moment: {sum(s.after for s in sites)}</div>"
            + form
            + f"<p><a href='/loto-board.csv?as_of={quote(as_of.strftime(_FMT))}'>"
            "Download board CSV</a></p>" + self._loto_board_table(sites)
        )
        return self.html("Lockout/tagout board", body)

    def _loto_board_table(self, sites: list[_Site]) -> str:
        rows = ""
        for site in sites:
            if site.oldest is None:
                oldest = "nothing still locked"
            else:
                oldest = (
                    f"<a href='/loto/{site.oldest['id']}'>"
                    f"{esc(site.oldest['lock_id'])}</a> "
                    f"{esc(site.oldest['equipment'])}, applied by "
                    f"{esc(site.oldest['applied_by'])} at "
                    f"{esc(site.oldest['applied_at'])}, "
                    f"<b>{site.oldest_age} minutes</b>"
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{site.still} still locked · {site.released} released"
                f" · {site.withdrawn} withdrawn"
                f" · {site.after} after the moment</td>"
                f"<td>{oldest}</td>"
                f"<td>{_share(site.released, site.live)}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>Entries</th>"
            "<th>Oldest still locked</th><th>Released share</th></tr>"
            + rows
            + "</table>"
        )

    def loto_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._loto_board_as_of(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        sites = self._loto_board_sites(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "site",
                "still_locked",
                "released",
                "withdrawn",
                "after_the_moment",
                "released_share",
                "oldest_lock_id",
                "oldest_equipment",
                "oldest_applied_by",
                "oldest_applied_at",
                "oldest_age_minutes",
            ]
        )
        for site in sites:
            oldest = site.oldest
            values: list[object] = [
                as_of.strftime(_FMT),
                site.name,
                site.still,
                site.released,
                site.withdrawn,
                site.after,
                _share(site.released, site.live),
                oldest["lock_id"] if oldest is not None else "",
                oldest["equipment"] if oldest is not None else "",
                oldest["applied_by"] if oldest is not None else "",
                oldest["applied_at"] if oldest is not None else "",
                site.oldest_age if oldest is not None else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("loto-board.csv", out.getvalue())
