"""Lock owner board: locks/tags per lock owner at a moment.

A view over the lockout/tagout register, not a second register.
29 CFR 1926.417 requires tags to identify plainly the equipment
or circuits being worked on, and 29 CFR 1910.147 defines the
authorized employee who applies the lock (README,
Lockout/tagout,
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.417);
neither sets a lock duration or a release target, so none is
assumed and each lock owner is read as recorded. The board is
read at an as-of moment the manager enters and nothing is
preselected. Per lock owner it shows live entries applied by
then, still locked and released by then, the released share in
Decimal and undefined when none live, the equipment and sites
covered, and the oldest still-locked lock with its age in
minutes. Withdrawn entries and ones applied after the entered
moment count apart and enter no live count, in the same order
as the lockout/tagout board. Recording, releasing, reopening,
withdrawing, or restoring an entry on the register screens
moves the board.
"""

import csv
import io
from datetime import datetime
from urllib.parse import quote

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .loto_actions import _FMT, _moment


class _Owner:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.still = 0
        self.released = 0
        self.equipment: set[str] = set()
        self.sites: set[int] = set()
        self.oldest: Row | None = None
        self.oldest_age = 0

    @property
    def released_share(self) -> str:
        return _share(self.released, self.live)


class LockOwnerBoardMixin(PageMixin):
    def _lock_owner_board_rows(
        self, conn: Connection, as_of: datetime
    ) -> tuple[list[_Owner], int, int]:
        owners: dict[str, _Owner] = {}
        withdrawn = 0
        after = 0
        for row in conn.execute("SELECT * FROM loto_entries ORDER BY applied_at, id"):
            name = str(row["applied_by"] or "")
            entry = owners.get(name)
            if entry is None:
                entry = _Owner(name)
                owners[name] = entry
            applied = _moment(row["applied_at"])
            if applied is None or applied > as_of:
                after += 1
                continue
            if int(row["withdrawn"]):
                withdrawn += 1
                continue
            entry.live += 1
            entry.equipment.add(str(row["equipment"]))
            entry.sites.add(int(row["site_id"]))
            released = _moment(row["released_at"]) if row["released_at"] else None
            if released is not None and released <= as_of:
                entry.released += 1
                continue
            entry.still += 1
            age = int((as_of - applied).total_seconds() // 60)
            if entry.oldest is None or age > entry.oldest_age:
                entry.oldest = row
                entry.oldest_age = age
        return list(owners.values()), withdrawn, after

    def _lock_owner_board_inputs(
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
                    + "<p><a href='/lock-owner-board'>Lock owner board</a></p>"
                )
                return None, self.html("Lock owner board", body)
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
                + "<p><a href='/lock-owner-board'>Lock owner board</a></p>"
            )
            return None, self.html("Lock owner board", body)
        return as_of, None

    def lock_owner_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._lock_owner_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD HH:MM)</label>"
            f"<input name='as_of' value='{esc(q.get('as_of', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Lock owner board</h1>"
            "<p>Locks and tags per lock owner as recorded, from "
            "the <a href='/loto'>lockout/tagout register</a>: live "
            "entries applied by the moment you enter, still locked "
            "and released by then, equipment and sites covered, "
            "and the oldest still-locked lock. No lock duration "
            "or release target is built in; the as-of moment is "
            "yours to enter. Record, release, reopen, withdraw, "
            "or restore an entry on the register screens and the "
            "board moves.</p>"
        )
        if as_of is None:
            recorded = conn.execute(
                "SELECT applied_by, COUNT(*) FROM loto_entries "
                "GROUP BY applied_by ORDER BY applied_by"
            ).fetchall()
            rows = "".join(
                f"<tr><td>{esc(name) if name else 'not recorded'}</td>"
                f"<td>{count} entries recorded</td></tr>"
                for name, count in recorded
            )
            body = (
                intro + "<p>Enter the as-of moment to read each "
                "lock owner then; no moment is assumed. One row "
                "per lock owner recorded:</p>"
                f"<div class='card'><b>owners: {len(recorded)}</b>"
                " · released share: undefined</div>"
                + form
                + "<table><tr><th>Lock owner</th>"
                "<th>Entries recorded</th></tr>" + rows + "</table>"
            )
            return self.html("Lock owner board", body)
        owners_list, withdrawn, after = self._lock_owner_board_rows(conn, as_of)
        live = sum(entry.live for entry in owners_list)
        still = sum(entry.still for entry in owners_list)
        released = sum(entry.released for entry in owners_list)
        body = (
            intro + f"<p>As of {as_of.strftime(_FMT)}.</p>"
            f"<div class='card'><b>owners: {len(owners_list)}</b>"
            f" · live: {live}"
            f" · still locked: {still}"
            f" · released: {released}"
            f" · released share: {_share(released, live)}"
            f" · withdrawn: {withdrawn}"
            f" · after the moment: {after}</div>"
            + form
            + f"<p><a href='/lock-owner-board.csv?as_of="
            f"{quote(as_of.strftime(_FMT))}'>"
            "Download board CSV</a></p>" + self._lock_owner_board_table(owners_list)
        )
        return self.html("Lock owner board", body)

    def _lock_owner_board_table(self, owners: list[_Owner]) -> str:
        rows = ""
        for entry in owners:
            if entry.live == 0:
                state = "none by then"
            elif entry.still:
                state = "still locked remaining"
            else:
                state = "all released"
            counts = (
                f"{entry.live} live · {entry.still} still locked · "
                f"{entry.released} released · {len(entry.equipment)} "
                f"equipment · {len(entry.sites)} sites"
            )
            if entry.oldest is None:
                oldest = "nothing still locked"
            else:
                oldest = (
                    f"<a href='/loto/{entry.oldest['id']}'>"
                    f"{esc(entry.oldest['lock_id'])}</a> "
                    f"{esc(entry.oldest['equipment'])}, applied at "
                    f"{esc(entry.oldest['applied_at'])}, "
                    f"<b>{entry.oldest_age} minutes</b>"
                )
            rows += (
                f"<tr><td>{esc(entry.name) if entry.name else 'not recorded'}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{entry.released_share}</td>"
                f"<td>{oldest}</td></tr>"
            )
        return (
            "<table><tr><th>Lock owner</th><th>State</th>"
            "<th>Entries</th><th>Released share</th>"
            "<th>Oldest still locked</th></tr>" + rows + "</table>"
        )

    def lock_owner_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._lock_owner_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        owners, _withdrawn, _after = self._lock_owner_board_rows(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "lock_owner",
                "live",
                "still_locked",
                "released",
                "released_share",
                "equipment",
                "sites",
                "oldest_lock_id",
                "oldest_equipment",
                "oldest_applied_at",
                "oldest_age_minutes",
            ]
        )
        for entry in owners:
            oldest = entry.oldest
            values: list[object] = [
                as_of.strftime(_FMT),
                entry.name if entry.name else "not recorded",
                entry.live,
                entry.still,
                entry.released,
                entry.released_share,
                len(entry.equipment),
                len(entry.sites),
                oldest["lock_id"] if oldest is not None else "",
                oldest["equipment"] if oldest is not None else "",
                oldest["applied_at"] if oldest is not None else "",
                entry.oldest_age if oldest is not None else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("lock-owner-board.csv", out.getvalue())
