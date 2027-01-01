"""Lockout/tagout transfer/release/reopen, split from loto_actions.py move-only."""

from datetime import datetime
from typing import TYPE_CHECKING

from ..importing_common import identity_key
from .common import (
    MOMENT_FMT,
    Connection,
    Fields,
    Response,
    Row,
    moment,
)
from .person_board_common import ReasonErrorsMixin

_FMT = MOMENT_FMT

_moment = moment


def _status(entry: Row) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    return "released" if entry["released_at"] else "still locked"


class LotoTransferActionsMixin(ReasonErrorsMixin):
    if TYPE_CHECKING:

        def _already_locked(
            self,
            conn: Connection,
            site_id: str,
            equipment: str,
            energy_source: str,
            isolation_point: str,
            applied_by: str,
            exclude_pk: object = 0,
            start: datetime | None = None,
            end: datetime | None = None,
        ) -> Row | None: ...
        def _loto_moment_life_error(
            self, conn: Connection, entry: Row, moment_text: str, what: str
        ) -> str: ...
        def _loto_refusal(self, entry: Row, errors: list[str]) -> Response: ...
        @staticmethod
        def _standing_transfer(entry: Row) -> datetime | None: ...

    def _loto_transfer(self, conn: Connection, entry: Row, f: Fields) -> Response:
        to_text = f.get("transferred_to", "").strip()
        at_text = f.get("transferred_at", "").strip()
        reason = f.get("reason", "").strip()
        errors = []
        if entry["released_at"]:
            errors.append(
                f"{entry['lock_id']} was already released at "
                f"{entry['released_at']} by {entry['released_by']}; "
                "a released lock cannot be transferred."
            )
        if not to_text:
            errors.append(
                "transferred_to is empty; enter it — it is never filled in for you."
            )
        elif identity_key(to_text) == identity_key(entry["applied_by"]):
            errors.append(
                f"{to_text} already holds {entry['lock_id']}; name the incoming holder."
            )
        at = _moment(at_text) if at_text else None
        if not at_text:
            errors.append(
                "transferred_at is empty; enter it — it is never filled in for you."
            )
        elif at is None:
            errors.append(
                f"transferred_at '{at_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        if at is not None:
            future = self.future_event_date_error(at_text[:10], "transferred_at")
            if future:
                errors.append(future)
            problem = self._loto_moment_life_error(
                conn, entry, at_text, "lockout/tagout transfer"
            )
            if problem:
                errors.append(problem)
            applied = _moment(entry["applied_at"])
            if applied is not None and at < applied:
                errors.append(
                    f"transferred_at {at_text} is before applied_at "
                    f"{entry['applied_at']}; check the transfer time."
                )
            standing = self._standing_transfer(entry)
            if standing is not None and at < standing:
                errors.append(
                    f"transferred_at {at_text} is before the standing "
                    f"transfer at {entry['transferred_at']} to "
                    f"{entry['applied_by']}; a handover is not dated "
                    "before the holder received the lock — check the "
                    "transfer time. Nothing was saved."
                )
        if not reason:
            errors.append("reason is empty; a handover needs its reason.")
        if to_text and not errors:
            present = self._already_locked(
                conn,
                str(entry["site_id"]),
                entry["equipment"],
                entry["energy_source"],
                entry["isolation_point"],
                to_text,
                entry["id"],
                start=at,
            )
            if present is not None:
                errors.append(
                    f"{to_text} already has {present['lock_id']} on "
                    f"{entry['equipment']} at {entry['isolation_point']} "
                    f"from {present['applied_at']} to "
                    f"{present['released_at'] or 'still locked'}; "
                    "transferring would count one person with two "
                    "locks on the same point over the same minutes."
                )
        if errors:
            return self._loto_refusal(entry, errors)
        note = (
            f"Transferred from {entry['applied_by']} to {to_text} "
            f"at {at_text}: {reason}"
        )
        conn.execute(
            "UPDATE loto_entries SET applied_by=?, transferred_at=?, "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (to_text, at_text, note, note, entry["id"]),
        )
        return self.redirect(f"/loto/{entry['id']}")

    def _loto_release(self, conn: Connection, entry: Row, f: Fields) -> Response:
        released_text = f.get("released_at", "").strip()
        released_by = f.get("released_by", "").strip()
        errors = []
        if entry["released_at"]:
            errors.append(
                f"{entry['lock_id']} was already released at "
                f"{entry['released_at']} by {entry['released_by']}; "
                "reopen the release with a reason before releasing again."
            )
        released = _moment(released_text) if released_text else None
        if not released_text:
            errors.append(
                "released_at is empty; enter it — it is never filled in for you."
            )
        elif released is None:
            errors.append(
                f"released_at '{released_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        if released is not None:
            future = self.future_event_date_error(released_text[:10], "released_at")
            if future:
                errors.append(future)
            problem = self._loto_moment_life_error(
                conn, entry, released_text, "lockout/tagout release"
            )
            if problem:
                errors.append(problem)
        applied = _moment(entry["applied_at"])
        if released is not None and applied is not None and released < applied:
            errors.append(
                f"released_at {released_text} is before applied_at "
                f"{entry['applied_at']}; check the release time."
            )
        standing = self._standing_transfer(entry)
        if released is not None and standing is not None and released < standing:
            errors.append(
                f"released_at {released_text} is before the standing "
                f"transfer at {entry['transferred_at']} to "
                f"{entry['applied_by']}; the lock is not released "
                "before its holder received it — check the release "
                "time. Nothing was saved."
            )
        if not released_by:
            errors.append(
                "released_by is empty; enter it — it is never filled in for you."
            )
        if errors:
            return self._loto_refusal(entry, errors)
        conn.execute(
            "UPDATE loto_entries SET released_at=?, released_by=? WHERE id=?",
            (released_text, released_by, entry["id"]),
        )
        return self.redirect(f"/loto/{entry['id']}")

    def _loto_correct_released_by(
        self, conn: Connection, entry: Row, f: Fields
    ) -> Response:
        released_by = f.get("released_by", "").strip()
        errors = self._reason_errors(f)
        if not entry["released_at"]:
            errors.append(
                f"{entry['lock_id']} has not been released; there is "
                "no released-by name to correct."
            )
        if not released_by:
            errors.append(
                "released_by is empty; enter it — it is never filled in for you."
            )
        elif released_by == entry["released_by"]:
            errors.append(
                f"released_by is already {released_by}; enter the corrected name."
            )
        if errors:
            return self._loto_refusal(entry, errors)
        note = (
            f"Released-by name corrected: {entry['released_by']} -> "
            f"{released_by}: {f['reason'].strip()} "
            f"({f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE loto_entries SET released_by=?, "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (released_by, note, note, entry["id"]),
        )
        return self.redirect(f"/loto/{entry['id']}")

    def _loto_reopen(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        event_date = f.get("event_date", "").strip()
        if event_date:
            problem = self._loto_moment_life_error(
                conn,
                entry,
                f"{event_date} 00:00",
                "lockout/tagout release reopening",
            )
            if problem:
                errors.append(problem)
        if not entry["released_at"]:
            errors.append(
                f"{entry['lock_id']} has not been released; there is "
                "no release to reopen."
            )
        present = self._already_locked(
            conn,
            str(entry["site_id"]),
            entry["equipment"],
            entry["energy_source"],
            entry["isolation_point"],
            entry["applied_by"],
            entry["id"],
            start=_moment(entry["applied_at"]),
        )
        if present is not None:
            errors.append(
                f"{present['applied_by']} already has {present['lock_id']} "
                f"on {present['equipment']} at {present['isolation_point']}  "
                f"from {present['applied_at']} to "
                f"{present['released_at'] or 'still locked'}; "
                "reopening this release would count one person with "
                "two locks on the same point over the same minutes."
            )
        if errors:
            return self._loto_refusal(entry, errors)
        note = (
            f"Release {entry['released_at']} by {entry['released_by']} "
            f"reopened: {f['reason'].strip()} ({f['actor'].strip()}, "
            f"{f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE loto_entries SET released_at='', released_by='', "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (note, note, entry["id"]),
        )
        return self.redirect(f"/loto/{entry['id']}")
