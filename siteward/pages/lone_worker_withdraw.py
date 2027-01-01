"""Lone worker withdraw and CSV, split move-only."""

import csv
import io
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast

from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    before_hire_worker_error,
    ended_company_worker_error,
)
from .common import fmt_moment as _fmt
from .common import parse_moment as _parse_moment
from .drills_actions import csv_cell as _csv_safe


def never_due_interval_error(
    start: datetime, end: datetime, interval: int
) -> str | None:
    """Refusal for an interval longer than the shift itself.

    The first check-in would fall due after the shift ends, so no
    check-in ever comes due and the missed list stays silent — the
    same never-come-due state a weekly Saturday plan item on the
    working calendar is refused for. An interval exactly the shift
    length stands: its one check-in is due at the end time.
    """
    length = int((end - start).total_seconds() // 60)
    if interval <= length:
        return None
    try:
        first_due = (start + timedelta(minutes=interval)).strftime("%H:%M")
        due_text = f"first check-in due {first_due}, after the shift ends"
    except OverflowError:
        due_text = "first check-in due after the shift ends"
    return (
        f"The check-in interval {interval} minutes is longer than "
        f"this {length}-minute shift ({start.strftime('%H:%M')}-"
        f"{end.strftime('%H:%M')}), so no check-in would ever come "
        f"due ({due_text}); enter an interval of at most {length} "
        "minutes. Nothing was saved."
    )


def overlapping_lone_shift(
    conn: Connection,
    worker_id: object,
    work_date: object,
    start_time: str,
    end_time: str,
    exclude_id: object = -1,
) -> Row | None:
    """The live lone shift for this worker on this date whose hours
    overlap start_time-end_time, if any. Touching at an endpoint
    (one ends 12:00, the next starts 12:00) is not an overlap.
    Stored times are canonical HH:MM, so text order is time order."""
    return cast(
        Row | None,
        conn.execute(
            "SELECT * FROM lone_worker_shifts WHERE worker_id=? "
            "AND work_date=? AND withdrawn=0 AND id<>? "
            "AND start_time<? AND ?<end_time ORDER BY start_time, id",
            (worker_id, work_date, exclude_id, end_time, start_time),
        ).fetchone(),
    )


class LoneWorkerWithdrawMixin(PageMixin):
    if TYPE_CHECKING:

        def _shift_or_404(
            self, conn: Connection, shift_id: str
        ) -> tuple[Row | None, Response | None]: ...
        def _slots(
            self, conn: Connection, shift: Row, as_of: datetime
        ) -> list[tuple[datetime, str, str]]: ...
        def _as_of(self, q: Fields, errors: list[str]) -> datetime | None: ...

        @staticmethod
        def _lone_counts(
            slots: list[tuple[datetime, str, str]],
        ) -> tuple[int, int, int]: ...

    def lone_worker_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        shift_id: str,
        action: str,
    ) -> Response:
        shift, missing_resp = self._shift_or_404(conn, shift_id)
        if shift is None:
            return cast(Response, missing_resp)
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if not reason:
            errors.append(f"{action.capitalize()} reason is required.")
        if action == "withdraw" and shift["withdrawn"]:
            errors.append("This shift is already withdrawn.")
        if action == "restore" and not shift["withdrawn"]:
            errors.append("This shift is not withdrawn.")
        if action == "restore" and shift["withdrawn"]:
            live = overlapping_lone_shift(
                conn,
                shift["worker_id"],
                shift["work_date"],
                str(shift["start_time"]),
                str(shift["end_time"]),
                shift["id"],
            )
            if live is not None:
                errors.append(
                    f"This shift {shift['start_time']}-{shift['end_time']} "
                    f"overlaps {shift['full_name']}'s live lone shift "
                    f"#{live['id']} {live['start_time']}-{live['end_time']} "
                    f"on {shift['work_date']}; one worker is not alone "
                    "in two places at once; already scheduled alone, "
                    "so this shift is not restored over it. "
                    "Nothing was saved."
                )
            # Restoring brings the shift back live at its site, so
            # the same site-life rule as scheduling it applies: a
            # shift dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (shift["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(shift["work_date"]), "lone shift")
            if problem:
                errors.append(problem)
            # The shift's standing moments revive with it: a
            # check-in or safe return dated after the site closed
            # (recorded before the shift was withdrawn, so closure
            # was not blocked) would stand dated outside the
            # site's life, the state closing the site before a
            # live lone check-in or return already refuses.
            moments = [
                (str(row[0])[:10], "lone check-in")
                for row in conn.execute(
                    "SELECT checked_at FROM lone_worker_checkins "
                    "WHERE shift_id=? ORDER BY checked_at",
                    (shift["id"],),
                )
            ]
            if shift["returned_at"]:
                moments.append((str(shift["returned_at"])[:10], "lone return"))
            for day, what in moments:
                problem = self.lifecycle_error(site, day, what)
                if problem:
                    errors.append(problem)
                    break
            # Same for the worker's company: a withdrawn shift does
            # not block ending the engagement before its date, but
            # restoring it afterwards would put live lone work on
            # a company no longer engaged that day, the state
            # scheduling refuses.
            worker = conn.execute(
                "SELECT * FROM workers WHERE id=?", (shift["worker_id"],)
            ).fetchone()
            ended = ended_company_worker_error(
                conn,
                worker,
                str(shift["work_date"]),
                f"a lone shift dated {shift['work_date']}",
            )
            if ended:
                errors.append(ended)
            # Same for the hire date: a withdrawn shift does not
            # block correcting it later, but restoring the shift
            # afterwards would put the worker alone on site
            # before they were hired, the state scheduling
            # refuses.
            before_hire = before_hire_worker_error(
                worker, str(shift["work_date"]), "A lone shift"
            )
            if before_hire:
                errors.append(before_hire)
            # Same for an interval longer than the shift, stored
            # before scheduling refused it: restoring would revive
            # a shift no check-in ever comes due on.
            start = _parse_moment(f"{shift['work_date']}T{shift['start_time']}")
            end = _parse_moment(f"{shift['work_date']}T{shift['end_time']}")
            if start is not None and end is not None and end > start:
                never_due = never_due_interval_error(
                    start, end, int(shift["interval_minutes"])
                )
                if never_due:
                    errors.append(never_due)
        if errors:
            return self.html(
                "Lone worker shift",
                "<h1>Lone worker shift</h1>" + self.errors_block(errors),
            )
        # Withdraw and restore stay named in the shift history:
        # clearing withdraw_reason on restore alone would leave a
        # restored shift reading as if it was never withdrawn.
        event = (
            f"{'withdrawn' if action == 'withdraw' else 'restored'}: "
            f"{reason} ({self.today_fn().isoformat()})"
        )
        history = (
            f"{shift['correction_note']}; {event}"
            if shift["correction_note"]
            else event
        )
        if action == "withdraw":
            conn.execute(
                "UPDATE lone_worker_shifts SET withdrawn=1,"
                "withdraw_reason=?,correction_note=? WHERE id=?",
                (reason, history, shift["id"]),
            )
        else:
            conn.execute(
                "UPDATE lone_worker_shifts SET withdrawn=0,"
                "withdraw_reason='',correction_note=? WHERE id=?",
                (history, shift["id"]),
            )
        store.audit(
            conn,
            "lone_worker_shift",
            shift["id"],
            "withdrawn" if action == "withdraw" else "restored",
            reason,
            on=self.today_fn(),
        )
        return self.redirect(f"/lone-workers/{shift['id']}")

    def lone_workers_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        errors: list[str] = []
        as_of = self._as_of(q, errors)
        if as_of is None:
            errors.append(
                "The export needs the as-of moment you enter; "
                "no file is written without it."
            )
            return self.html(
                "Lone worker check-ins",
                "<h1>Lone / remote worker check-ins</h1>" + self.errors_block(errors),
                "400 Bad Request",
            )
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "employee_id",
                "full_name",
                "site",
                "location",
                "contact",
                "due",
                "status",
                "met_by",
                "as_of",
                "correction_note",
            ]
        )
        for shift in conn.execute(
            "SELECT l.*, w.full_name, w.employee_id, s.name AS site_name "
            "FROM lone_worker_shifts l "
            "JOIN workers w ON w.id=l.worker_id "
            "JOIN sites s ON s.id=l.site_id WHERE l.withdrawn=0 "
            "ORDER BY l.work_date, l.start_time, l.id"
        ):
            for due, status, met_by in self._slots(conn, shift, as_of):
                writer.writerow(
                    [
                        _csv_safe(shift["employee_id"]),
                        _csv_safe(shift["full_name"]),
                        _csv_safe(shift["site_name"]),
                        _csv_safe(shift["location"]),
                        _csv_safe(shift["contact_name"]),
                        _fmt(due),
                        status,
                        met_by,
                        _fmt(as_of),
                        _csv_safe(shift["correction_note"] or ""),
                    ]
                )
        return self.download("lone-worker-checkins.csv", buf.getvalue())
