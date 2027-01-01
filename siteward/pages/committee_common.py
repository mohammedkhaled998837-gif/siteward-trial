"""Shared reads and helpers for the safety committee pages."""

from collections.abc import Iterable
from datetime import date, timedelta
from typing import cast

from ..importing_common import identity_key
from .common import Connection, PageMixin, Response, Row
from .drills_actions import csv_cell as _csv_cell

__all__ = [
    "CommitteeCommonMixin",
    "_csv_cell",
    "_empty_field_errors",
    "_identical_live_meeting",
    "_identical_meeting_error",
    "_next_due",
]


def _identical_live_meeting(
    conn: Connection,
    site_id: object,
    meeting_date: str,
    chair: str,
    cadence_days: int,
    notes: str,
    exclude_id: object = None,
    exclude_meeting_id: str = "",
) -> Row | None:
    """The standing live meeting identical to these values, if any.

    One meeting entered twice — resubmitted under a new ID, restored
    after an identical re-recording, or chair-corrected into a copy —
    is the same meeting and is never counted twice. A withdrawn
    meeting does not block.
    """
    for other in conn.execute(
        "SELECT * FROM committee_meetings WHERE site_id=? "
        "AND meeting_date=? AND withdrawn=0 ORDER BY id",
        (site_id, meeting_date),
    ):
        if exclude_id is not None and other["id"] == exclude_id:
            continue
        if (
            exclude_meeting_id
            and str(other["meeting_id"]).lower() == exclude_meeting_id.lower()
        ):
            continue
        if (
            identity_key(str(other["chair"])) == identity_key(chair)
            and int(other["cadence_days"]) == cadence_days
            and identity_key(str(other["notes"] or "")) == identity_key(notes)
        ):
            return cast(Row, other)
    return None


def _identical_meeting_error(other: Row) -> str:
    return (
        f"This meeting is already recorded as "
        f"{other['meeting_id']} with the same site, "
        f"date, chair, cadence and notes; the same "
        f"meeting is never recorded twice. "
        f"Nothing was saved."
    )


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
