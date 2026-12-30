"""Shared reads and helpers for the safety committee pages."""

from collections.abc import Iterable
from datetime import date, timedelta
from typing import cast

from .common import Connection, PageMixin, Response, Row
from .drills_actions import csv_cell as _csv_cell

__all__ = ["CommitteeCommonMixin", "_csv_cell", "_empty_field_errors", "_next_due"]


def _next_due(meeting: Row) -> str:
    start = date.fromisoformat(meeting["meeting_date"])
    return (start + timedelta(days=int(meeting["cadence_days"]))).isoformat()


def _empty_field_errors(pairs: Iterable[tuple[str, str]]) -> list[str]:
    return [
        f"{k} is empty; enter it — it is never filled in for you."
        for k, v in pairs
        if not v
    ]


class CommitteeCommonMixin(PageMixin):
    # -- shared reads ---------------------------------------------------
    def _meeting(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT m.*, s.name AS site_name FROM committee_meetings m "
                "JOIN sites s ON s.id=m.site_id WHERE m.id=?",
                (pk,),
            ).fetchone(),
        )

    def _decision_rows(self, conn: Connection, meeting_pk: object) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT d.*, a.status AS action_status, a.title AS action_title "
                "FROM committee_decisions d "
                "LEFT JOIN actions a ON a.id=d.action_id "
                "WHERE d.meeting_id=? ORDER BY d.due_date, d.id",
                (meeting_pk,),
            ).fetchall(),
        )

    @staticmethod
    def _overdue(decision: Row, today: str) -> bool:
        if decision["due_date"] >= today:
            return False
        # Closed work is done; open or unconverted past-due work is
        # overdue. A withdrawn action does not close a decision.
        return bool(decision["action_status"] != "closed")

    def _counts(self, conn: Connection, today: str) -> tuple[int, int, int]:
        meetings = conn.execute(
            "SELECT COUNT(*) FROM committee_meetings WHERE withdrawn=0"
        ).fetchone()[0]
        decisions = conn.execute(
            "SELECT d.*, a.status AS action_status FROM committee_decisions d "
            "JOIN committee_meetings m ON m.id=d.meeting_id "
            "LEFT JOIN actions a ON a.id=d.action_id WHERE m.withdrawn=0"
        ).fetchall()
        overdue = sum(1 for d in decisions if self._overdue(d, today))
        return int(meetings), len(decisions), overdue

    def _committee_refusal(self, m: Row, errors: list[str]) -> Response:
        return self.html(
            "Safety committee meeting",
            self.errors_block(errors)
            + f"<p><a href='/committee/{m['id']}'>Back to meeting</a></p>",
        )
