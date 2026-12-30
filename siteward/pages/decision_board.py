"""Decision board: spawned-action decisions per site at a date.

A view over the spawned_action_decisions register, not a
second register. When a returned inspection round is reworked
and resubmitted, the actions spawned from the first version
are kept, amended, or withdrawn by one recorded decision —
never duplicated by the rework — and the board reads those
same recorded decisions per site at a date the manager
enters; nothing is assumed or preselected. A decision decided
after the entered date had not been decided then and is
counted apart. The keep share is Decimal and undefined when
no decision had been decided by then; no keep target is
assumed. Correcting a decision on the round's spawned
actions screen, with its written correction reason, moves
the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share_undefined_nonpositive as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell


class DecisionBoardMixin(BoardCommonMixin):
    def _decision_board_sites(self, conn: Connection) -> list[Row]:
        return conn.execute("SELECT * FROM sites ORDER BY name, id").fetchall()

    def _decision_board_decisions(self, conn: Connection) -> list[Row]:
        return conn.execute(
            "SELECT d.*, a.title AS action_title, a.site_id AS site_id "
            "FROM spawned_action_decisions d "
            "JOIN actions a ON a.id=d.action_id "
            "ORDER BY d.decided_date, d.id"
        ).fetchall()

    def _decision_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Decision board",
            href="/decision-board",
        )

    def _decision_counts(
        self, decisions: list[Row], site_id: int | None, stamp: str | None
    ) -> dict[str, int]:
        counts = {"decisions": 0, "keep": 0, "amend": 0, "withdraw": 0}
        for decision in decisions:
            if site_id is not None and int(decision["site_id"]) != site_id:
                continue
            if stamp is not None and str(decision["decided_date"]) > stamp:
                continue
            counts["decisions"] += 1
            choice = str(decision["choice"])
            if choice in counts:
                counts[choice] += 1
        return counts

    def _decision_latest(
        self, decisions: list[Row], site_id: int | None, stamp: str
    ) -> Row | None:
        latest: Row | None = None
        for decision in decisions:
            if site_id is not None and int(decision["site_id"]) != site_id:
                continue
            if str(decision["decided_date"]) <= stamp:
                latest = decision
        return latest

    def decision_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._decision_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites = self._decision_board_sites(conn)
        decisions = self._decision_board_decisions(conn)
        # The header is the sum of the printed per-site rows (and
        # of the CSV). A decision whose action names a site that
        # is not printed is counted apart, never in the header.
        site_ids = {int(site["id"]) for site in sites}
        printed = [d for d in decisions if int(d["site_id"]) in site_ids]
        orphan = [d for d in decisions if int(d["site_id"]) not in site_ids]
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Decision board</h1>"
            "<p>Every keep, amend, or withdraw decision recorded "
            "for the actions spawned by a reworked "
            "<a href='/inspections'>inspection round</a>, per site "
            "at the date you enter: how many had been decided by "
            "then, how they split, and the latest one. Correct a "
            "decision on the round's spawned actions screen and "
            "the board moves.</p>"
        )
        if asof is None:
            apart = (
                f" · orphan decisions: {len(orphan)}"
                " (their site is not printed; counted apart)"
                if orphan
                else ""
            )
            body = (
                intro + "<p>Enter the as-of date to read the "
                "decisions decided by then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · decisions: {len(printed)}"
                f" · keep share: undefined{apart}</div>"
                + form
                + self._decision_board_table(sites, decisions, None)
            )
            return self.html("Decision board", body)
        stamp = asof.isoformat()
        total = self._decision_counts(printed, None, stamp)
        orphan_by_then = sum(1 for d in orphan if str(d["decided_date"]) <= stamp)
        apart = (
            f" · orphan decisions decided by then: {orphan_by_then}"
            " (their site is not printed; counted apart)"
            if orphan_by_then
            else ""
        )
        with_decisions = sum(
            1
            for site in sites
            if self._decision_counts(decisions, int(site["id"]), stamp)["decisions"]
        )
        after = sum(1 for d in decisions if str(d["decided_date"]) > stamp)
        latest = self._decision_latest(printed, None, stamp)
        named = ""
        if latest is not None:
            named = (
                f" · latest decision: {esc(latest['action_title'])}"
                f" ({esc(latest['choice'])}, {esc(latest['decided_date'])})"
            )
        body = (
            intro + f"<p>As of {stamp}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with decisions: {with_decisions}"
            f" · without decisions: {len(sites) - with_decisions}"
            f" · decisions: {total['decisions']}"
            f" · keep: {total['keep']}"
            f" · amend: {total['amend']}"
            f" · withdraw: {total['withdraw']}"
            f" · keep share: {_share(total['keep'], total['decisions'])}"
            f"{named}{apart}"
            f" · decided after: {after}</div>"
            + form
            + f"<p><a href='/decision-board.csv?asof={quote(stamp)}'>"
            "Download board CSV</a></p>"
            + self._decision_board_table(sites, decisions, stamp)
        )
        return self.html("Decision board", body)

    def _decision_board_table(
        self, sites: list[Row], decisions: list[Row], stamp: str | None
    ) -> str:
        rows = ""
        for site in sites:
            if stamp is None:
                counts = self._decision_counts(decisions, int(site["id"]), None)
                share = "undefined"
                latest_text = ""
            else:
                counts = self._decision_counts(decisions, int(site["id"]), stamp)
                share = _share(counts["keep"], counts["decisions"])
                latest = self._decision_latest(decisions, int(site["id"]), stamp)
                latest_text = (
                    f"{esc(latest['action_title'])}"
                    f" ({esc(latest['choice'])}, {esc(latest['decided_date'])})"
                    if latest is not None
                    else ""
                )
            rows += (
                f"<tr><td>{esc(site['name'])}</td>"
                f"<td>{counts['decisions']}</td>"
                f"<td>{counts['keep']}</td>"
                f"<td>{counts['amend']}</td>"
                f"<td>{counts['withdraw']}</td>"
                f"<td>{share}</td>"
                f"<td>{latest_text}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>Decisions</th>"
            "<th>Keep</th><th>Amend</th><th>Withdraw</th>"
            "<th>Keep share</th><th>Latest decision</th></tr>" + rows + "</table>"
        )

    def decision_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._decision_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        stamp = asof.isoformat()
        sites = self._decision_board_sites(conn)
        decisions = self._decision_board_decisions(conn)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "decisions",
                "keep",
                "amend",
                "withdraw",
                "keep_share",
                "latest_decision",
                "latest_choice",
                "latest_date",
            ]
        )
        for site in sites:
            counts = self._decision_counts(decisions, int(site["id"]), stamp)
            latest = self._decision_latest(decisions, int(site["id"]), stamp)
            values: list[object] = [
                stamp,
                site["name"],
                counts["decisions"],
                counts["keep"],
                counts["amend"],
                counts["withdraw"],
                _share(counts["keep"], counts["decisions"]),
                latest["action_title"] if latest is not None else "",
                latest["choice"] if latest is not None else "",
                latest["decided_date"] if latest is not None else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("decision-board.csv", out.getvalue())
