"""Action history board: corrective-action events per type at a date.

A view over the corrective-action history recorded on the
action screens, not a second register. Assigning, closing,
reopening, withdrawing or restoring an action records its
history event with the day it happened and its detail; the
action board reads actions per site by due date, this board
reads the history itself (README, near misses & hazards;
1926.20(b)(2) requires frequent and regular inspections by
competent persons).
Links:
https://www.ecfr.gov/current/title-29/section-1926.20

The board is read at an as-of date the manager enters and
nothing is assumed or preselected; no source sets a share of
history events, so none is held. Per event type it shows the
events dated by then, the actions touched, the share of
counted events in Decimal (undefined when none), and the
latest event named with its action, detail and date. Events
dated after the entered date and undated legacy rows enter
no count and are named apart. Assigning, closing, reopening,
withdrawing or restoring an action on the action screens
moves the board.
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


class ActionHistoryBoardMixin(HistoryBoardMixin):
    def _action_history_board_types(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_EventType], int, int, int]:
        def latest_text(row: Row) -> str:
            detail = str(row["detail"])
            if detail:
                return f"{detail} on {row['event_date']}"
            return f"on {row['event_date']}"

        return history_board_types(
            conn,
            asof,
            query=(
                "SELECT h.*, a.title AS action_title "
                "FROM action_history h "
                "JOIN actions a ON a.id=h.action_id "
                "ORDER BY h.id"
            ),
            touched_column="action_id",
            ref_column="action_title",
            latest_text=latest_text,
        )

    def _action_history_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Action history board",
            href="/action-history-board",
        )

    def action_history_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._action_history_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        types, counted, after, undated = self._action_history_board_types(conn, asof)
        touched = len({pk for kind in types for pk in kind.touched})
        form = board_asof_form(q)
        intro = (
            "<h1>Action history board</h1>"
            "<p>Corrective-action history events per event type, "
            "from the <a href='/actions'>corrective actions</a>: "
            "assigning, closing, reopening, withdrawing or "
            "restoring an action records its history event with "
            "the day it happened. The as-of date is yours to "
            "enter; work an action on its screen and the board "
            "moves.</p>"
        )
        body = history_board_page_body(
            intro,
            asof,
            form,
            "/action-history-board.csv",
            self._action_history_board_table(types, counted, asof),
            type_count=len(types),
            counted=counted,
            touched=touched,
            noun="actions",
            undated=undated,
            after=after,
        )
        return self.html("Action history board", body)

    def _action_history_board_table(
        self, types: list[_EventType], counted: int, asof: date | None
    ) -> str:
        return history_board_table(types, counted, asof, "actions")

    def action_history_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._action_history_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        types, counted, _after, _undated = self._action_history_board_types(conn, asof)
        return self._history_board_csv(
            asof,
            types,
            counted,
            noun="actions",
            ref_header="latest_action",
            filename="action-history-board.csv",
        )
