"""Lone worker shift detail: check-in, safe return, withdraw, CSV."""

from datetime import datetime
from typing import cast

from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
)
from .common import fmt_moment as _fmt
from .common import parse_moment as _parse_moment
from .lone_worker_withdraw import (
    LoneWorkerWithdrawMixin,
    never_due_interval_error,
    overlapping_lone_shift,
)

__all__ = [
    "LoneWorkerDetailMixin",
    "never_due_interval_error",
    "overlapping_lone_shift",
]


class LoneWorkerDetailMixin(LoneWorkerWithdrawMixin):
    # CorrectRecordsMixin provides these earlier in the SitewardApp MRO.
    @staticmethod
    def _too_long(label: str, value: str, limit: int) -> str | None: ...

    @staticmethod
    def _control_char(
        label: str, value: str, long_text: bool = False
    ) -> str | None: ...

    # LoneWorkersMixin provides these; declared for the type checker.
    def _slots(
        self, conn: Connection, shift: Row, as_of: datetime
    ) -> list[tuple[datetime, str, str]]:
        raise NotImplementedError

    @staticmethod
    def _lone_counts(
        slots: list[tuple[datetime, str, str]],
    ) -> tuple[int, int, int]:
        raise NotImplementedError

    def _shift_or_404(
        self, conn: Connection, shift_id: str
    ) -> tuple[Row | None, Response | None]:
        raise NotImplementedError

    def _as_of(self, q: Fields, errors: list[str]) -> datetime | None:
        raise NotImplementedError

    def _future_moment_error(self, label: str, moment: datetime) -> str | None:
        # A check-in or a safe return happened: dated after today
        # (the usual one-day typo) it has not happened yet, and a
        # future return would close the shift and block the real
        # check-ins while the worker is still out.
        today = self.today_fn()
        if moment.date() > today:
            return (
                f"{label} at {_fmt(moment)} is after today "
                f"{today.isoformat()}; it has not happened yet. "
                "Nothing was saved."
            )
        return None

    def lone_worker_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        shift_id: str,
    ) -> Response:
        shift, missing_resp = self._shift_or_404(conn, shift_id)
        if shift is None:
            return cast(Response, missing_resp)
        errors: list[str] = []
        as_of = self._as_of(q, errors)
        body = (
            f"<h1>{esc(shift['full_name'])} alone at "
            f"{esc(shift['location'])}</h1>"
            f"<p>{esc(shift['work_date'])} {esc(shift['start_time'])}–"
            f"{esc(shift['end_time'])} at {esc(shift['site_name'])}; "
            f"task {esc(shift['task'] or '—')}; check in every "
            f"{shift['interval_minutes']} minutes to "
            f"{esc(shift['contact_name'])}.</p>"
        )
        if shift["correction_note"]:
            body += f"<p>{esc(shift['correction_note'])}</p>"
        if shift["withdrawn"]:
            body += (
                f"<div class='warn'>This shift is withdrawn — "
                f"{esc(shift['withdraw_reason'])}. It is not counted "
                "and takes no check-ins until restored.</div>"
            )
        elif shift["returned_at"]:
            body += (
                "<div class='ok'>Returned safe "
                f"{esc(shift['returned_at'].replace('T', ' '))} — "
                f"{esc(shift['close_reason'])}.</div>"
            )
        if errors:
            body += self.errors_block(errors)
        body += (
            "<form method='get' "
            f"action='/lone-workers/{shift['id']}'>"
            "<label>As of <input name='as_of' type='datetime-local' "
            f"value='{esc(q.get('as_of', ''))}' required></label>"
            "<button>Show expected check-ins</button></form>"
        )
        if as_of is not None and not shift["withdrawn"]:
            slots = self._slots(conn, shift, as_of)
            met, missed, pending = self._lone_counts(slots)
            rows = "".join(
                f"<tr><td>{_fmt(due)}</td><td>{status}</td><td>{esc(met_by)}</td></tr>"
                for due, status, met_by in slots
            )
            body += (
                f"<p>Met {met}, missed {missed}, not yet due "
                f"{pending} as of {esc(_fmt(as_of))}.</p>"
                "<table><tr><th>Due</th><th>Status</th>"
                f"<th>Met by check-in</th></tr>{rows}</table>"
            )
        checkins = conn.execute(
            "SELECT * FROM lone_worker_checkins WHERE shift_id=? ORDER BY checked_at",
            (shift["id"],),
        ).fetchall()
        if checkins:
            rows = "".join(
                f"<tr><td>{esc(r['checked_at'].replace('T', ' '))}</td>"
                f"<td>{esc(r['method'])}</td><td>{esc(r['taken_by'])}</td>"
                f"<td>{esc(r['note'])}</td></tr>"
                for r in checkins
            )
            body += (
                "<h2>Recorded check-ins</h2><table><tr><th>When</th>"
                "<th>Method</th><th>Taken by</th><th>Note</th></tr>"
                f"{rows}</table>"
            )
        if not shift["withdrawn"] and not shift["returned_at"]:
            body += (
                "<div class='card'><h2>Record a check-in</h2>"
                f"<form method='post' "
                f"action='/lone-workers/{shift['id']}/check-in'>"
                "<label>Checked in at <input name='checked_at' "
                "type='datetime-local' required></label>"
                "<label>Method (phone, radio, visit…) "
                "<input name='method' required></label>"
                "<label>Taken by <input name='taken_by' required></label>"
                "<label>Note <input name='note'></label>"
                "<button>Record the check-in</button></form></div>"
                "<div class='card'><h2>Returned safe</h2>"
                f"<form method='post' "
                f"action='/lone-workers/{shift['id']}/close'>"
                "<label>Returned at <input name='returned_at' "
                "type='datetime-local' required></label>"
                "<label>Note <input name='reason' required></label>"
                "<button>Record the safe return</button></form></div>"
            )
        if not shift["withdrawn"]:
            body += (
                "<div class='card'><h2>Correct the contact</h2>"
                f"<form method='post' "
                f"action='/lone-workers/{shift['id']}/correct-contact'>"
                "<label>Contact who receives check-ins "
                f"<input name='contact_name' "
                f"value='{esc(shift['contact_name'])}' required></label>"
                "<label>Reason <input name='reason' required></label>"
                "<button>Correct the contact</button></form></div>"
            )
        action = "restore" if shift["withdrawn"] else "withdraw"
        body += (
            f"<div class='card'><h2>{action.capitalize()} this shift</h2>"
            f"<form method='post' "
            f"action='/lone-workers/{shift['id']}/{action}'>"
            f"<label>{action.capitalize()} reason "
            "<input name='reason' required></label>"
            f"<button>{action.capitalize()}</button></form></div>"
            "<p><a href='/lone-workers'>All lone shifts</a></p>"
        )
        return self.html("Lone worker shift", body)

    def lone_worker_checkin(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        shift_id: str,
    ) -> Response:
        shift, missing_resp = self._shift_or_404(conn, shift_id)
        if shift is None:
            return cast(Response, missing_resp)
        errors: list[str] = []
        if shift["withdrawn"]:
            errors.append(
                "This shift is withdrawn, so it takes no check-ins "
                "until it is restored; nothing was saved."
            )
        if shift["returned_at"]:
            errors.append(
                "This worker is already recorded returned safe, so "
                "no further check-in is recorded; nothing was saved."
            )
        raw_at = f.get("checked_at", "").strip()
        moment = _parse_moment(raw_at)
        start = _parse_moment(f"{shift['work_date']}T{shift['start_time']}")
        if moment is None:
            errors.append(f"Check-in moment '{raw_at}' is not a valid date and time.")
        elif start is not None and moment < start:
            errors.append(
                f"A check-in at {_fmt(moment)} is before the shift "
                f"start {_fmt(start)}; nothing was saved."
            )
        if moment is not None:
            problem = self._future_moment_error("A check-in", moment)
            if problem:
                errors.append(problem)
        method_text = f.get("method", "").strip()
        taken_by = f.get("taken_by", "").strip()
        note = f.get("note", "").strip()
        if not method_text:
            errors.append("Check-in method is required.")
        if not taken_by:
            errors.append("Who took the check-in is required.")
        for label, value in (
            ("Method", method_text),
            ("Taken by", taken_by),
            ("Note", note),
        ):
            problem = self._too_long(label, value, 300) or self._control_char(
                label, value
            )
            if problem:
                errors.append(problem)
        if moment is not None:
            # One moment, however it is written: store and compare
            # the canonical form so the same check-in is not
            # recorded twice under another written form.
            raw_at = moment.strftime("%Y-%m-%dT%H:%M")
            dup = conn.execute(
                "SELECT id FROM lone_worker_checkins WHERE shift_id=? AND checked_at=?",
                (shift["id"], raw_at),
            ).fetchone()
            if dup is not None:
                errors.append(
                    f"A check-in at {_fmt(moment)} is already recorded "
                    "for this shift; it is not recorded twice. "
                    "Nothing was saved."
                )
        if errors:
            return self.html(
                "Lone worker shift",
                "<h1>Lone worker shift</h1>" + self.errors_block(errors),
            )
        conn.execute(
            "INSERT INTO lone_worker_checkins(shift_id,checked_at,method,"
            "taken_by,note) VALUES(?,?,?,?,?)",
            (shift["id"], raw_at, method_text, taken_by, note),
        )
        store.audit(
            conn,
            "lone_worker_shift",
            shift["id"],
            "check-in",
            f"{raw_at} by {method_text} taken by {taken_by}",
            on=self.today_fn(),
        )
        return self.redirect(f"/lone-workers/{shift['id']}")

    def lone_worker_close(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        shift_id: str,
    ) -> Response:
        shift, missing_resp = self._shift_or_404(conn, shift_id)
        if shift is None:
            return cast(Response, missing_resp)
        errors: list[str] = []
        if shift["withdrawn"]:
            errors.append(
                "This shift is withdrawn; restore it before recording "
                "a return. Nothing was saved."
            )
        if shift["returned_at"]:
            errors.append(
                "The safe return is already recorded; it is not "
                "recorded twice. Nothing was saved."
            )
        raw_at = f.get("returned_at", "").strip()
        moment = _parse_moment(raw_at)
        start = _parse_moment(f"{shift['work_date']}T{shift['start_time']}")
        if moment is None:
            errors.append(f"Return moment '{raw_at}' is not a valid date and time.")
        elif start is not None and moment < start:
            errors.append("The return is before the shift start; nothing was saved.")
        if moment is not None:
            problem = self._future_moment_error("The return", moment)
            if problem:
                errors.append(problem)
        if moment is not None:
            raw_at = moment.strftime("%Y-%m-%dT%H:%M")
            # A check-in after a recorded return is refused at the
            # check-in door; the return door must refuse the same
            # state typed the other way round (the hour one early),
            # or the worker reads returned safe before she last
            # checked in. A return in the last check-in minute
            # itself stands.
            last = conn.execute(
                "SELECT MAX(checked_at) FROM lone_worker_checkins WHERE shift_id=?",
                (shift["id"],),
            ).fetchone()[0]
            if last and raw_at < str(last):
                errors.append(
                    f"The return at {raw_at} is before the last "
                    f"check-in recorded at {last}; the worker cannot "
                    "be back before she last checked in. "
                    "Nothing was saved."
                )
        reason = f.get("reason", "").strip()
        if not reason:
            errors.append("A note on the safe return is required.")
        if errors:
            return self.html(
                "Lone worker shift",
                "<h1>Lone worker shift</h1>" + self.errors_block(errors),
            )
        conn.execute(
            "UPDATE lone_worker_shifts SET returned_at=?,close_reason=? WHERE id=?",
            (raw_at, reason, shift["id"]),
        )
        store.audit(
            conn,
            "lone_worker_shift",
            shift["id"],
            "returned safe",
            reason,
            on=self.today_fn(),
        )
        return self.redirect(f"/lone-workers/{shift['id']}")

    def lone_worker_correct_contact(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        shift_id: str,
    ) -> Response:
        shift, missing_resp = self._shift_or_404(conn, shift_id)
        if shift is None:
            return cast(Response, missing_resp)
        contact = f.get("contact_name", "").strip()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if shift["withdrawn"]:
            errors.append(
                "This shift is withdrawn; restore it before correcting "
                "the contact. Nothing was saved."
            )
        if not contact:
            errors.append("The contact name is required; nothing was saved.")
        elif contact == shift["contact_name"]:
            errors.append(f"The contact is already {contact}; nothing was saved.")
        if not reason:
            errors.append("A reason for the correction is required; nothing was saved.")
        for label, value in (("Contact", contact), ("Reason", reason)):
            problem = self._too_long(label, value, 300) or self._control_char(
                label, value
            )
            if problem:
                errors.append(problem)
        if errors:
            return self.html(
                "Lone worker shift",
                "<h1>Lone worker shift</h1>" + self.errors_block(errors),
            )
        note = f"Contact corrected from {shift['contact_name']} to {contact}: {reason}"
        if shift["correction_note"]:
            note = f"{shift['correction_note']}; {note}"
        conn.execute(
            "UPDATE lone_worker_shifts SET contact_name=?,correction_note=? WHERE id=?",
            (contact, note, shift["id"]),
        )
        store.audit(
            conn,
            "lone_worker_shift",
            shift["id"],
            "contact corrected",
            note,
            on=self.today_fn(),
        )
        return self.redirect(f"/lone-workers/{shift['id']}")
