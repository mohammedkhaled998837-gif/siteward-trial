"""Operator board: crane lift plans per operator at a date.

A view over the crane lift plan register, not a second register.
29 CFR 1926.1417(c)(1) requires the rated capacities (load
charts) be readily available in the cab; 1926.1417(o)(1) forbids
operating in excess of the rated capacity; 1926.1417(o)(3)
requires the load weight be verified from a recognised source
or calculation, or by trial hoist where it exceeds 75 percent
of the maximum rated capacity at the longest radius
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417)
(README, Crane lift plans). No paragraph sets a critical-lift
threshold or an operator quota, so critical follows the
threshold percent the manager entered for each plan, exactly as
on the register, the operator is read as recorded, and the
board is read at a date the manager enters; nothing is assumed
or preselected. Per operator the board names the live plans by
status at that date (planned, approved, completed, from the
planned, approved and completed dates, so an approval or
completion after the date enters no count then), the critical
and above-75-percent plans, the plans past their planned date
and not completed by then with the oldest named, the pending
pre-lift checklist items as they stand now on plans not
completed by then (the completion gate), the cranes and sites
touched, the highest percent of chart, and the completed share
in Decimal (undefined when the operator has no live plan then).
Withdrawn plans and plans planned after the entered date are
counted apart and enter no live count; an operator with no live
plan by then is named. Planning, approving, checking,
completing, correcting, withdrawing, or restoring a plan on the
lift screens moves the board.
"""

from .common import Connection, Fields, Files, Response
from .lift_board_common import LiftBoardMixin


class OperatorBoardMixin(LiftBoardMixin):
    def operator_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        return self._lift_board(
            conn,
            method,
            q,
            f,
            files,
            title="Operator board",
            href="/operator-board",
            group_column="operator",
            peer_column="crane",
            groups_label="operators",
            peer_label="cranes",
        )

    def operator_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        return self._lift_board_csv(
            conn,
            method,
            q,
            f,
            files,
            title="Operator board",
            href="/operator-board",
            group_column="operator",
            peer_column="crane",
            peer_label="cranes",
        )
