"""Lone/remote worker check-in pages.

The manager schedules a lone shift and enters the check-in interval
in minutes; the program prescribes no interval and preselects none.
Expected check-ins fall due at start+interval, start+2*interval, ...
up to and including the end time. A slot is met by a check-in
recorded after the previous due time and on or before this one (the
first slot's window opens at the shift start); a late check-in does
not erase the slot it missed, it can meet the next one. Slots after
a recorded safe return are not expected. HSE lone-working guidance
(monitoring and keeping in touch, pre-agreed intervals of regular
contact, a reliable return-to-base system) is labelled guidance in
the README; it sets no interval.
"""

from datetime import datetime, timedelta
from typing import cast

from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    before_hire_worker_error,
    ended_company_worker_error,
    esc,
    written_whole_value,
)
from .common import fmt_moment as _fmt
from .common import parse_moment as _parse_moment
from .drills_actions import csv_cell as _csv_safe
from .lone_worker_detail import (
    LoneWorkerDetailMixin,
    never_due_interval_error,
    overlapping_lone_shift,
)

__all__ = ["LoneWorkersMixin", "_csv_safe", "_fmt", "_parse_moment"]

_GUIDANCE = (
    "Guidance (not a federal rule): HSE lone-working guidance says "
    "to monitor lone workers and keep in touch, with pre-agreed "
    "intervals of regular contact and a reliable system to confirm "
    "the worker has returned to base. It sets no interval — the "
    "interval, contact and what happens on a missed check-in are "
    "yours to agree and enter here."
)


def lone_slots(
    conn: Connection, shift: Row, as_of: datetime
) -> list[tuple[datetime, str, str]]:
    """(due, status, met-by) per expected slot as of a moment."""
    start = _parse_moment(f"{shift['work_date']}T{shift['start_time']}")
    end = _parse_moment(f"{shift['work_date']}T{shift['end_time']}")
    assert start is not None and end is not None
    returned = _parse_moment(shift["returned_at"]) if shift["returned_at"] else None
    checkins = [
        _parse_moment(r["checked_at"])
        for r in conn.execute(
            "SELECT checked_at FROM lone_worker_checkins "
            "WHERE shift_id=? ORDER BY checked_at",
            (shift["id"],),
        )
    ]
    slots: list[tuple[datetime, str, str]] = []
    interval = int(shift["interval_minutes"])
    if interval <= 0 or interval > (end - start).total_seconds() // 60:
        # A shift stored before the interval was checked by
        # value can carry an interval whose first due time is
        # past the shift end (or past the calendar): it has no
        # expected slots, and adding it would overflow instead
        # of reading the record. A non-positive interval would
        # never advance the due time.
        return slots
    previous = start
    due = start + timedelta(minutes=interval)
    while due <= end:
        if returned is not None and due > returned:
            break
        met_by = ""
        for moment in checkins:
            if moment is not None and moment > as_of:
                continue
            if moment is not None and previous < moment <= due:
                met_by = _fmt(moment)
                break
            if previous == start and moment == start:
                met_by = _fmt(moment)
                break
        if met_by:
            status = "met"
        elif due <= as_of:
            status = "missed"
        else:
            status = "not yet due"
        slots.append((due, status, met_by))
        previous = due
        due = due + timedelta(minutes=interval)
    return slots


class LoneWorkersMixin(LoneWorkerDetailMixin):
    # CorrectRecordsMixin provides these earlier in the SitewardApp MRO.
    @staticmethod
    def _too_long(label: str, value: str, limit: int) -> str | None: ...

    @staticmethod
    def _control_char(
        label: str, value: str, long_text: bool = False
    ) -> str | None: ...

    # -- slots ------------------------------------------------------------
    def _slots(
        self, conn: Connection, shift: Row, as_of: datetime
    ) -> list[tuple[datetime, str, str]]:
        return lone_slots(conn, shift, as_of)

    @staticmethod
    def _lone_counts(slots: list[tuple[datetime, str, str]]) -> tuple[int, int, int]:
        met = sum(1 for _d, s, _m in slots if s == "met")
        missed = sum(1 for _d, s, _m in slots if s == "missed")
        return met, missed, len(slots) - met - missed

    def _shift_or_404(
        self, conn: Connection, shift_id: str
    ) -> tuple[Row | None, Response | None]:
        shift = conn.execute(
            "SELECT l.*, w.full_name, w.employee_id, s.name AS site_name "
            "FROM lone_worker_shifts l "
            "JOIN workers w ON w.id=l.worker_id "
            "JOIN sites s ON s.id=l.site_id WHERE l.id=?",
            (int(shift_id),),
        ).fetchone()
        if shift is None:
            return None, self.html(
                "Lone worker shift",
                "<h1>Lone worker shift</h1><p>No such shift.</p>",
            )
        return cast(Row, shift), None

    def _as_of(self, q: Fields, errors: list[str]) -> datetime | None:
        raw = q.get("as_of", "").strip()
        if not raw:
            return None
        moment = _parse_moment(raw)
        if moment is None:
            errors.append(
                f"As-of moment '{raw}' is not a valid date and time; "
                "no missed list is shown for it."
            )
        return moment

    # -- list + schedule ----------------------------------------------------
    def lone_workers(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._lone_schedule(conn, f)
        errors: list[str] = []
        as_of = self._as_of(q, errors)
        body = (
            "<h1>Lone / remote worker check-ins</h1>"
            f"<p>{esc(_GUIDANCE)}</p>"
            "<p>Expected check-ins fall due one entered interval "
            "after the start and every interval after that, up to "
            "the end time. A check-in after a due time does not "
            "erase that slot; it can meet the next one.</p>"
        )
        if errors:
            body += self.errors_block(errors)
        body += (
            "<div class='card'><h2>Missed check-ins as of</h2>"
            "<form method='get' action='/lone-workers'>"
            "<label>As of <input name='as_of' type='datetime-local' "
            f"value='{esc(q.get('as_of', ''))}' required></label>"
            "<button>Show met, missed and not yet due</button></form>"
        )
        shifts = conn.execute(
            "SELECT l.*, w.full_name, w.employee_id, s.name AS site_name "
            "FROM lone_worker_shifts l "
            "JOIN workers w ON w.id=l.worker_id "
            "JOIN sites s ON s.id=l.site_id "
            "ORDER BY l.work_date DESC, l.start_time, l.id LIMIT 100"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM lone_worker_shifts").fetchone()[0]
        if as_of is not None:
            # The missed list is a safety list, not a display list:
            # it reads every live shift, never only the latest 100
            # shown below, so an older missed shift cannot hide
            # behind newer ones and read as "none".
            live_shifts = conn.execute(
                "SELECT l.*, w.full_name, w.employee_id, s.name AS site_name "
                "FROM lone_worker_shifts l "
                "JOIN workers w ON w.id=l.worker_id "
                "JOIN sites s ON s.id=l.site_id WHERE l.withdrawn=0 "
                "ORDER BY l.work_date DESC, l.start_time, l.id"
            ).fetchall()
            missed_rows = ""
            for shift in live_shifts:
                for due, status, _met in self._slots(conn, shift, as_of):
                    if status == "missed":
                        missed_rows += (
                            f"<tr><td>{esc(shift['full_name'])} "
                            f"({esc(shift['employee_id'])})</td>"
                            f"<td>{esc(shift['site_name'])}</td>"
                            f"<td>{esc(shift['location'])}</td>"
                            f"<td>{_fmt(due)}</td>"
                            f"<td>{esc(shift['contact_name'])}</td></tr>"
                        )
            body += (
                "<h3>Missed check-ins</h3>"
                + (
                    "<table><tr><th>Worker</th><th>Site</th>"
                    "<th>Location</th><th>Due</th><th>Contact</th>"
                    f"</tr>{missed_rows}</table>"
                    if missed_rows
                    else f"<p>No missed check-ins as of {esc(_fmt(as_of))}.</p>"
                )
                + f"<p><a href='/lone-workers.csv?as_of="
                f"{esc(q.get('as_of', ''))}'>Download the expected "
                "slots as CSV</a></p>"
            )
        body += "</div>"
        if shifts:
            rows = ""
            for shift in shifts:
                if shift["withdrawn"]:
                    state = f"withdrawn — {esc(shift['withdraw_reason'])}"
                    counts = "not counted while withdrawn"
                elif shift["returned_at"]:
                    state = (
                        f"returned safe {esc(shift['returned_at'].replace('T', ' '))}"
                    )
                    counts = self._lone_counts_text(conn, shift, as_of)
                else:
                    state = "scheduled"
                    counts = self._lone_counts_text(conn, shift, as_of)
                rows += (
                    f"<tr><td>{esc(shift['work_date'])} "
                    f"{esc(shift['start_time'])}–{esc(shift['end_time'])}</td>"
                    f"<td><a href='/lone-workers/{shift['id']}'>"
                    f"{esc(shift['full_name'])}</a> "
                    f"({esc(shift['employee_id'])})</td>"
                    f"<td>{esc(shift['site_name'])}</td>"
                    f"<td>{esc(shift['location'])}</td>"
                    f"<td>every {shift['interval_minutes']} minutes "
                    f"to {esc(shift['contact_name'])}</td>"
                    f"<td>{counts}</td><td>{state}</td></tr>"
                )
            body += (
                "<div class='card'><h2>Scheduled lone shifts</h2>"
                f"<p class='small'>Showing latest {len(shifts)} of "
                f"{total}.</p><table><tr><th>When</th><th>Worker</th>"
                "<th>Site</th><th>Location</th><th>Check-ins</th>"
                f"<th>As of</th><th>State</th></tr>{rows}</table></div>"
            )
        worker_opts = "".join(
            f"<option value='{w['id']}'>{esc(w['full_name'])} "
            f"({esc(w['employee_id'])})</option>"
            for w in conn.execute(
                "SELECT id, full_name, employee_id FROM workers "
                "ORDER BY full_name, employee_id"
            )
        )
        body += (
            "<div class='card'><h2>Schedule a lone shift</h2>"
            "<form method='post' action='/lone-workers'>"
            "<label>Worker <select name='worker_id'>"
            f"<option value=''>— choose —</option>{worker_opts}"
            "</select></label>"
            "<label>Site <select name='site_id'>"
            f"{self.site_options(conn, '', choose=True)}</select></label>"
            "<label>Work date <input name='work_date' type='date' "
            "required></label>"
            "<label>Start time <input name='start_time' type='time' "
            "required></label>"
            "<label>End time <input name='end_time' type='time' "
            "required></label>"
            "<label>Check-in interval in minutes (you enter it; "
            "nothing is preselected) "
            "<input name='interval_minutes' inputmode='numeric' "
            "required></label>"
            "<label>Contact who receives check-ins "
            "<input name='contact_name' required></label>"
            "<label>Location <input name='location' required></label>"
            "<label>Task <input name='task'></label>"
            "<button>Schedule the shift</button></form></div>"
        )
        return self.html("Lone worker check-ins", body)

    def _lone_counts_text(
        self, conn: Connection, shift: Row, as_of: datetime | None
    ) -> str:
        if as_of is None:
            return "enter an as-of moment"
        met, missed, pending = self._lone_counts(self._slots(conn, shift, as_of))
        return f"Met {met}, missed {missed}, not yet due {pending}"

    def _lone_schedule(self, conn: Connection, f: Fields) -> Response:
        errors: list[str] = []
        worker = site = None
        # Read the chosen ids by value, like the interval below:
        # decimal digits in any script, leading zeros are padding
        # (5000 zeros before 1 is worker 1, which int() on the
        # written text cannot read), and a superscript digit or a
        # huge written id names no recorded worker or site, so it
        # is refused by name instead of crashing the schedule.
        worker_id = written_whole_value(f.get("worker_id", ""))
        if worker_id > 0:
            worker = conn.execute(
                "SELECT * FROM workers WHERE id=?", (worker_id,)
            ).fetchone()
        if worker is None:
            errors.append("Choose the lone worker — it is never filled in.")
        site_id = written_whole_value(f.get("site_id", ""))
        if site_id > 0:
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            errors.append("Choose a site — it is never filled in.")
        work_date = f.get("work_date", "").strip()
        if not self.valid_date(work_date):
            errors.append(f"Work date '{work_date}' is not a valid YYYY-MM-DD date.")
        start_time = f.get("start_time", "").strip()
        end_time = f.get("end_time", "").strip()
        start = _parse_moment(f"{work_date}T{start_time}")
        end = _parse_moment(f"{work_date}T{end_time}")
        if start is None:
            errors.append(f"Start time '{start_time}' is not a valid time.")
        if end is None:
            errors.append(f"End time '{end_time}' is not a valid time.")
        if start is not None and end is not None and end <= start:
            errors.append(
                "The end time must be after the start time; nothing was saved."
            )
        # Read the times by value: 08:00:00 is the same start as
        # 08:00, so the duplicate check below and the stored
        # shift both see one spelling.
        if start is not None:
            start_time = start.strftime("%H:%M")
        if end is not None:
            end_time = end.strftime("%H:%M")
        raw_interval = f.get("interval_minutes", "").strip()
        # Read the interval by value, like the other written
        # counts: decimal digits in any script, leading zeros are
        # padding (5000 zeros before 60 is 60, which int() on the
        # written text cannot read), and a superscript digit is
        # not a decimal digit. An interval putting the first due
        # time past any date that can be shown is refused by
        # name instead of being stored to crash the slot list.
        interval = written_whole_value(raw_interval)
        if interval <= 0:
            errors.append(
                "The check-in interval must be a whole number of "
                "minutes above zero, entered by you; nothing was saved."
            )
        elif start is not None:
            try:
                start + timedelta(minutes=interval)
            except OverflowError:
                errors.append(
                    "The check-in interval puts the first check-in "
                    "past any date that can be shown; enter the "
                    "interval you agreed. Nothing was saved."
                )
        if interval > 0 and start is not None and end is not None and end > start:
            problem = never_due_interval_error(start, end, interval)
            if problem:
                errors.append(problem)
        contact = f.get("contact_name", "").strip()
        location = f.get("location", "").strip()
        task = f.get("task", "").strip()
        if not contact:
            errors.append(
                "The contact who receives check-ins is required — "
                "it is never filled in."
            )
        if not location:
            errors.append("Location is required — it is never filled in.")
        for label, value in (
            ("Contact", contact),
            ("Location", location),
            ("Task", task),
        ):
            problem = self._too_long(label, value, 300) or self._control_char(
                label, value
            )
            if problem:
                errors.append(problem)
        if site is not None and self.valid_date(work_date):
            problem = self.lifecycle_error(site, work_date, "lone shift")
            if problem:
                errors.append(problem)
        if worker is not None and self.valid_date(work_date):
            ended = ended_company_worker_error(
                conn, worker, work_date, f"a lone shift dated {work_date}"
            )
            if ended:
                errors.append(ended)
            # Nor alone before they were hired: correcting the
            # hire date past a standing lone shift is refused, so
            # scheduling one before the hire date must refuse too.
            before_hire = before_hire_worker_error(worker, work_date, "A lone shift")
            if before_hire:
                errors.append(before_hire)
        if (
            worker is not None
            and self.valid_date(work_date)
            and start is not None
            and end is not None
            and end > start
        ):
            dup = overlapping_lone_shift(
                conn, worker["id"], work_date, start_time, end_time
            )
            if dup is not None:
                errors.append(
                    f"This shift {start_time}-{end_time} overlaps "
                    f"{worker['full_name']}'s live lone shift "
                    f"#{dup['id']} {dup['start_time']}-{dup['end_time']} "
                    f"on {work_date}; one worker is not alone in two "
                    "places at once; already scheduled alone, and "
                    "the same shift is not scheduled twice. "
                    "Nothing was saved."
                )
        if errors or worker is None or site is None:
            return self.html(
                "Lone worker check-ins",
                "<h1>Lone / remote worker check-ins</h1>" + self.errors_block(errors),
            )
        cur = conn.execute(
            "INSERT INTO lone_worker_shifts(worker_id,site_id,work_date,"
            "start_time,end_time,interval_minutes,contact_name,location,"
            "task,created_date) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                worker["id"],
                site["id"],
                work_date,
                start_time,
                end_time,
                interval,
                contact,
                location,
                task,
                self.today_fn().isoformat(),
            ),
        )
        shift_id = int(cur.lastrowid or 0)
        store.audit(
            conn,
            "lone_worker_shift",
            shift_id,
            "scheduled",
            f"{work_date} {start_time}-{end_time} {worker['full_name']} "
            f"every {interval} minutes to {contact}",
            on=self.today_fn(),
        )
        return self.redirect(f"/lone-workers/{shift_id}")
