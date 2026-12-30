"""Lock releaser board: releases per releaser at a moment.

A view over the lockout/tagout register, not a second register.
29 CFR 1926.417 requires tags to identify plainly the equipment
or circuits being worked on, and 29 CFR 1910.147 defines the
authorized employee who applies the lock (README,
Lockout/tagout,
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.417);
the register names a release by someone other than the person
who applied the lock, and neither standard sets a releaser
quota, an own-lock target, or a lock duration, so none is
assumed and each releaser is read as recorded. The board is
read at an as-of moment the manager enters and nothing is
preselected. Per releaser it shows live releases by then split
own lock and someone else's lock, the own-lock share in
Decimal and undefined when none live, the equipment, sites,
and lock owners touched, and the latest live release with its
minutes before the moment. Withdrawn entries and releases
after the entered moment count apart and enter no live count.
Releasing, reopening, withdrawing, or restoring an entry on
the register screens moves the board.
"""

import csv
import io
from datetime import datetime
from urllib.parse import quote

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .loto_actions import _FMT, _moment


class _Releaser:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.own = 0
        self.other = 0
        self.equipment: set[str] = set()
        self.sites: set[int] = set()
        self.owners: set[str] = set()
        self.latest: Row | None = None
        self.latest_at: datetime | None = None
        self.latest_minutes = 0

    @property
    def own_share(self) -> str:
        return _share(self.own, self.live)


class LockReleaserBoardMixin(PageMixin):
    def _lock_releaser_board_rows(
        self, conn: Connection, as_of: datetime
    ) -> tuple[list[_Releaser], int, int]:
        releasers: dict[str, _Releaser] = {}
        withdrawn = 0
        after = 0
        for row in conn.execute(
            "SELECT * FROM loto_entries WHERE released_by <> '' "
            "ORDER BY released_at, id"
        ):
            name = str(row["released_by"] or "")
            entry = releasers.get(name)
            if entry is None:
                entry = _Releaser(name)
                releasers[name] = entry
            released = _moment(row["released_at"]) if row["released_at"] else None
            if released is None or released > as_of:
                after += 1
                continue
            if int(row["withdrawn"]):
                withdrawn += 1
                continue
            entry.live += 1
            entry.equipment.add(str(row["equipment"]))
            entry.sites.add(int(row["site_id"]))
            entry.owners.add(str(row["applied_by"]))
            if name.strip().lower() == str(row["applied_by"]).strip().lower():
                entry.own += 1
            else:
                entry.other += 1
            if entry.latest_at is None or released > entry.latest_at:
                entry.latest = row
                entry.latest_at = released
                entry.latest_minutes = int((as_of - released).total_seconds() // 60)
        return list(releasers.values()), withdrawn, after

    def _lock_releaser_board_inputs(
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
                    + "<p><a href='/lock-releaser-board'>Lock releaser board</a></p>"
                )
                return None, self.html("Lock releaser board", body)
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
                + "<p><a href='/lock-releaser-board'>Lock releaser board</a></p>"
            )
            return None, self.html("Lock releaser board", body)
        return as_of, None

    def lock_releaser_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._lock_releaser_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD HH:MM)</label>"
            f"<input name='as_of' value='{esc(q.get('as_of', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Lock releaser board</h1>"
            "<p>Releases per releaser as recorded, from "
            "the <a href='/loto'>lockout/tagout register</a>: live "
            "releases by the moment you enter, split own lock and "
            "someone else's lock, equipment, sites, and lock "
            "owners touched, and the latest live release. No "
            "releaser quota, own-lock target, or lock duration is "
            "built in; the as-of moment is yours to enter. "
            "Release, reopen, withdraw, or restore an entry on "
            "the register screens and the board moves.</p>"
        )
        if as_of is None:
            recorded = conn.execute(
                "SELECT released_by, COUNT(*) FROM loto_entries "
                "WHERE released_by <> '' "
                "GROUP BY released_by ORDER BY released_by"
            ).fetchall()
            rows = "".join(
                f"<tr><td>{esc(name)}</td><td>{count} releases recorded</td></tr>"
                for name, count in recorded
            )
            body = (
                intro + "<p>Enter the as-of moment to read each "
                "releaser then; no moment is assumed. One row per "
                "releaser recorded:</p>"
                f"<div class='card'><b>releasers: {len(recorded)}</b>"
                " · own-lock share: undefined</div>"
                + form
                + "<table><tr><th>Releaser</th>"
                "<th>Releases recorded</th></tr>" + rows + "</table>"
            )
            return self.html("Lock releaser board", body)
        releasers_list, withdrawn, after = self._lock_releaser_board_rows(conn, as_of)
        live = sum(entry.live for entry in releasers_list)
        own = sum(entry.own for entry in releasers_list)
        other = sum(entry.other for entry in releasers_list)
        body = (
            intro + f"<p>As of {as_of.strftime(_FMT)}.</p>"
            f"<div class='card'><b>releasers: {len(releasers_list)}</b>"
            f" · live releases: {live}"
            f" · own lock: {own}"
            f" · someone else's lock: {other}"
            f" · own-lock share: {_share(own, live)}"
            f" · withdrawn: {withdrawn}"
            f" · after the moment: {after}</div>"
            + form
            + f"<p><a href='/lock-releaser-board.csv?as_of="
            f"{quote(as_of.strftime(_FMT))}'>"
            "Download board CSV</a></p>"
            + self._lock_releaser_board_table(releasers_list)
        )
        return self.html("Lock releaser board", body)

    def _lock_releaser_board_table(self, releasers: list[_Releaser]) -> str:
        rows = ""
        for entry in releasers:
            if entry.live == 0:
                state = "no live release by then"
            elif entry.other:
                state = "released someone else's lock"
            else:
                state = "own locks only"
            counts = (
                f"{entry.live} live · {entry.own} own lock · "
                f"{entry.other} someone else's lock · "
                f"{len(entry.equipment)} equipment · "
                f"{len(entry.sites)} sites · "
                f"{len(entry.owners)} lock owners"
            )
            if entry.latest is None:
                latest = "no live release by then"
            else:
                latest = (
                    f"<a href='/loto/{entry.latest['id']}'>"
                    f"{esc(entry.latest['lock_id'])}</a> "
                    f"{esc(entry.latest['equipment'])}, released at "
                    f"{esc(entry.latest['released_at'])}, "
                    f"<b>{entry.latest_minutes} minutes</b> before"
                )
            rows += (
                f"<tr><td>{esc(entry.name) if entry.name else 'not recorded'}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{entry.own_share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Releaser</th><th>State</th>"
            "<th>Releases</th><th>Own-lock share</th>"
            "<th>Latest live release</th></tr>" + rows + "</table>"
        )

    def lock_releaser_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._lock_releaser_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        releasers, _withdrawn, _after = self._lock_releaser_board_rows(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "releaser",
                "live",
                "own_lock",
                "someone_elses_lock",
                "own_lock_share",
                "equipment",
                "sites",
                "lock_owners",
                "latest_lock_id",
                "latest_equipment",
                "latest_released_at",
                "latest_minutes_before",
            ]
        )
        for entry in releasers:
            latest = entry.latest
            values: list[object] = [
                as_of.strftime(_FMT),
                entry.name if entry.name else "not recorded",
                entry.live,
                entry.own,
                entry.other,
                entry.own_share,
                len(entry.equipment),
                len(entry.sites),
                len(entry.owners),
                latest["lock_id"] if latest is not None else "",
                latest["equipment"] if latest is not None else "",
                latest["released_at"] if latest is not None else "",
                entry.latest_minutes if latest is not None else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("lock-releaser-board.csv", out.getvalue())
