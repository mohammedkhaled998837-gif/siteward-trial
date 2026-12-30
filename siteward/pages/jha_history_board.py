"""JHA history board: revision-history events per type at a date.

A view over the job hazard analysis revision history, not a
second register. A signed analysis is not edited: revising it
starts a new draft revision and the signed revision stays in
the revision history, and withdraw and restore keep the history
(README, Job hazard analyses; OSHA job hazard analysis
guidance: review the analysis and update it as the job changes).
Links:
https://www.osha.gov/sites/default/files/Job_Hazard_Analysis_Worksheet.pdf

The board is read at an as-of date the manager enters and
nothing is assumed or preselected; no source sets a share of
history events, so none is held. Per event type it shows the
events dated by then, the analyses touched, the share of
counted events in Decimal (undefined when none), and the
latest event named with its analysis, revision and actor.
Events dated after the entered date and undated legacy rows
enter no count and are named apart. Recording, reviewing,
signing, revising, withdrawing or restoring an analysis on
the JHA screens moves the board.
"""

from datetime import date

from .boards_common import EventType as _EventType
from .boards_common import (
    HistoryBoardMixin,
    board_asof_form,
    history_board_page_body,
    history_board_table,
    history_board_types,
)
from .common import Connection, Fields, Files, Response, Row


class JhaHistoryBoardMixin(HistoryBoardMixin):
    def _jha_history_board_types(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_EventType], int, int, int]:
        def latest_text(row: Row) -> str:
            return (
                f"revision {row['revision']} by {row['actor']} on {row['event_date']}"
            )

        return history_board_types(
            conn,
            asof,
            query=(
                "SELECT h.*, j.jha_id AS analysis_ref "
                "FROM jha_history h "
                "JOIN job_hazard_analyses j ON j.id=h.jha_id "
                "ORDER BY h.id"
            ),
            touched_column="jha_id",
            ref_column="analysis_ref",
            latest_text=latest_text,
        )

    def _jha_history_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="JHA history board",
            href="/jha-history-board",
        )

    def jha_history_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._jha_history_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        types, counted, after, undated = self._jha_history_board_types(conn, asof)
        touched = len({pk for kind in types for pk in kind.touched})
        form = board_asof_form(q)
        intro = (
            "<h1>JHA history board</h1>"
            "<p>Revision-history events per event type, from the "
            "<a href='/jha'>job hazard analyses</a>: a signed "
            "analysis is not edited, revising it starts a new "
            "draft revision and the signed revision stays in the "
            "revision history, and withdraw and restore keep the "
            "history. The as-of date is yours to enter; record, "
            "review, sign, revise, withdraw or restore an "
            "analysis and the board moves.</p>"
        )
        body = history_board_page_body(
            intro,
            asof,
            form,
            "/jha-history-board.csv",
            self._jha_history_board_table(types, counted, asof),
            type_count=len(types),
            counted=counted,
            touched=touched,
            noun="analyses",
            undated=undated,
            after=after,
        )
        return self.html("JHA history board", body)

    def _jha_history_board_table(
        self, types: list[_EventType], counted: int, asof: date | None
    ) -> str:
        return history_board_table(types, counted, asof, "analyses")

    def jha_history_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._jha_history_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        types, counted, _after, _undated = self._jha_history_board_types(conn, asof)
        return self._history_board_csv(
            asof,
            types,
            counted,
            noun="analyses",
            ref_header="latest_analysis",
            filename="jha-history-board.csv",
        )
