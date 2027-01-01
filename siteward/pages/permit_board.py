"""Permit board: today's permits by manager-entered validity.

The board is a view over the permits register, grouped for the
day: active today, expired-unclosed (past the entered end and
still open), not yet started, and finished.  The validity window
is the starts_at..ends_at the issuer entered on each permit; the
program preselects and claims no validity period of its own, and
an expired-unclosed permit is flagged by name, never auto-closed.
Closing or cancelling on the permits screen moves the board.
"""

import csv
import io
from datetime import date

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell

OPEN_STATES = ("issued", "open", "suspended")


def board_state(permit: Row, asof: date) -> str:
    if permit["state"] not in OPEN_STATES:
        return "finished"
    starts = date.fromisoformat(permit["starts_at"][:10])
    ends = date.fromisoformat(permit["ends_at"][:10])
    if ends < asof:
        return "expired-unclosed"
    if starts > asof:
        return "not yet started"
    return "active"


def board_note(permit: Row, asof: date) -> str:
    state = board_state(permit, asof)
    starts = date.fromisoformat(permit["starts_at"][:10])
    ends = date.fromisoformat(permit["ends_at"][:10])
    if state == "active":
        left = (ends - asof).days
        if left == 0:
            return "ends today"
        return f"{left} day{'s' if left != 1 else ''} left"
    if state == "expired-unclosed":
        past = (asof - ends).days
        return f"{past} day{'s' if past != 1 else ''} past its entered end"
    if state == "not yet started":
        wait = (starts - asof).days
        return f"starts in {wait} day{'s' if wait != 1 else ''}"
    return str(permit["state"])


class PermitBoardMixin(PageMixin):
    # CorrectRecordsMixin provides these earlier in the MRO.
    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def _board_rows(self, conn: Connection) -> list[Row]:
        return conn.execute(
            "SELECT * FROM permits ORDER BY ends_at, permit_id"
        ).fetchall()

    def permit_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Permit board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        permits = self._board_rows(conn)
        counts = {
            "active": 0,
            "expired-unclosed": 0,
            "not yet started": 0,
            "finished": 0,
        }
        sections: dict[str, str] = {name: "" for name in counts}
        for p in permits:
            state = board_state(p, asof)
            counts[state] += 1
            sections[state] += (
                f"<tr><td>{esc(p['permit_id'])}</td>"
                f"<td>{esc(p['type'])}</td><td>{esc(p['site'])}</td>"
                f"<td>{esc(p['location'])}</td>"
                f"<td>{esc(p['starts_at'])} → {esc(p['ends_at'])}</td>"
                f"<td>{esc(board_note(p, asof))}"
                f"<br>issued by {esc(p['issued_by'])}"
                + (f"<br>controls: {esc(p['controls'])}" if p["controls"] else "")
                + "</td></tr>"
            )
        body = (
            "<h1>Permit board</h1>"
            f"<p>As of {asof.isoformat()}. Validity is the window "
            "the issuer entered on each permit (its entered end "
            "included); no validity is preselected or claimed by "
            "the program. Expired-unclosed permits are flagged by "
            "name and never auto-closed — close or cancel them on "
            "the <a href='/permits'>permits screen</a>.</p>"
            f"<div class='card'><b>Active today: {counts['active']}</b>"
            f" · expired-unclosed: {counts['expired-unclosed']}"
            f" · not yet started: {counts['not yet started']}"
            f" · finished: {counts['finished']}</div>"
            f"<p><a href='/permit-board.csv?asof={asof.isoformat()}'>"
            "Download board CSV</a></p>"
        )
        for name in ("active", "expired-unclosed", "not yet started", "finished"):
            body += (
                f"<h2>{name} ({counts[name]})</h2>"
                "<table><tr><th>Permit</th><th>Type</th><th>Site</th>"
                "<th>Location</th><th>Entered window</th><th></th></tr>"
                + (sections[name] or "<tr><td>none</td></tr>")
                + "</table>"
            )
        return self.html("Permit board", body)

    def permit_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Permit board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "permit_id",
                "type",
                "site",
                "location",
                "starts_at",
                "ends_at",
                "state",
                "board_state",
                "board_note",
                "asof",
                "issued_by",
                "controls",
                "correction_note",
            ]
        )
        for p in self._board_rows(conn):
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        p["permit_id"],
                        p["type"],
                        p["site"],
                        p["location"],
                        p["starts_at"],
                        p["ends_at"],
                        p["state"],
                        board_state(p, asof),
                        board_note(p, asof),
                        asof.isoformat(),
                        p["issued_by"],
                        p["controls"],
                        p["correction_note"],
                    )
                ]
            )
        return self.download("permit-board.csv", out.getvalue())
