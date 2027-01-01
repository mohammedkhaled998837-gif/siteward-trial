"""Toolbox talk detail pages: correct, withdraw, restore, CSV."""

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
from .toolbox_withdraw import ToolboxWithdrawMixin


class ToolboxDetailMixin(ToolboxWithdrawMixin):
    # ToolboxMixin provides these; declared for the type checker.
    def _attendance(self, conn: Connection, talk_id: int) -> list[Row]:
        raise NotImplementedError

    @staticmethod
    def _summary(rows: list[Row]) -> tuple[int, int, str]:
        raise NotImplementedError

    def _checked_attendees(
        self,
        conn: Connection,
        fields: Fields,
        expected_ids: set[int],
        errors: list[str],
    ) -> set[int]:
        raise NotImplementedError

    def _talk_fields(self, fields: Fields, errors: list[str]) -> tuple[str, str, str]:
        raise NotImplementedError

    def _duplicate_talk(
        self,
        conn: Connection,
        site_id: int,
        talk_date: str,
        topic: str,
        exclude_id: int | None = None,
    ) -> Row | None:
        raise NotImplementedError

    def _talk_or_404(
        self, conn: Connection, talk_id: str
    ) -> tuple[Row | None, Response | None]:
        talk = conn.execute(
            "SELECT t.*, s.name AS site_name FROM toolbox_talks t "
            "JOIN sites s ON s.id=t.site_id WHERE t.id=?",
            (int(talk_id),),
        ).fetchone()
        if talk is None:
            return None, self.html(
                "Toolbox talk",
                "<h1>Toolbox talk</h1><p>No such talk.</p>",
                "404 Not Found",
            )
        return cast(Row, talk), None

    @staticmethod
    def _corrections(conn: Connection, talk_id: int) -> list[Row]:
        """Corrections and withdraw/restore events, oldest first.

        The reason is required at correction time; it is read back
        here so the talk page and the attendance CSV name every
        correction instead of the changed count looking original.
        Withdraw and restore reasons are read back too, so a
        restored talk does not read as if it was never withdrawn.
        """
        return conn.execute(
            "SELECT event, event_date, detail FROM audit_log "
            "WHERE entity='toolbox_talk' AND entity_id=? "
            "AND event IN ('corrected', 'withdrawn', 'restored') "
            "ORDER BY id",
            (talk_id,),
        ).fetchall()

    def toolbox_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        talk_id: str,
    ) -> Response:
        talk, missing_resp = self._talk_or_404(conn, talk_id)
        if talk is None:
            return cast(Response, missing_resp)
        rows = self._attendance(conn, talk["id"])
        present, missing, pct = self._summary(rows)
        present_rows = "".join(
            f"<li>{esc(r['full_name'])} ({esc(r['employee_id'])})</li>"
            for r in rows
            if r["present"]
        )
        missing_rows = "".join(
            f"<li>{esc(r['full_name'])} ({esc(r['employee_id'])})</li>"
            for r in rows
            if not r["present"]
        )
        state = (
            f"<div class='warn'>Withdrawn — {esc(talk['withdraw_reason'])}</div>"
            if talk["withdrawn"]
            else ""
        )
        ticks = ""
        for r in rows:
            worker = conn.execute(
                "SELECT id FROM workers WHERE employee_id=?",
                (r["employee_id"],),
            ).fetchone()
            key = worker["id"] if worker is not None else r["id"]
            checked = " checked" if r["present"] else ""
            ticks += (
                f"<label><input type='checkbox' "
                f"name='attendee_{key}' value='1'{checked}> "
                f"{esc(r['full_name'])} ({esc(r['employee_id'])})"
                "</label>"
            )
        withdraw_form = (
            "<form method='post' "
            f"action='/toolbox/{talk['id']}/restore'>"
            "<label>Restore reason <input name='reason' required>"
            "</label><button>Restore the talk</button></form>"
            if talk["withdrawn"]
            else "<form method='post' "
            f"action='/toolbox/{talk['id']}/withdraw'>"
            "<label>Withdraw reason <input name='reason' required>"
            "</label><button>Withdraw the talk</button></form>"
        )
        body = (
            f"<h1>Toolbox talk — {esc(talk['topic'])}</h1>{state}"
            f"<p>{esc(talk['talk_date'])} at {esc(talk['site_name'])}, "
            f"presented by {esc(talk['presenter'])}.</p>"
            + (f"<p>{esc(talk['notes'])}</p>" if talk["notes"] else "")
            + f"<p><b>Present {present} of {present + missing} "
            f"({pct})</b>; <b>Missing {missing}</b>.</p>"
            f"<div class='grid'><div class='card'><h2>Present</h2>"
            f"<ul>{present_rows or '<li>—</li>'}</ul></div>"
            f"<div class='card'><h2>Missing</h2>"
            f"<ul>{missing_rows or '<li>—</li>'}</ul></div></div>"
            + "".join(
                f"<p>{esc(c['event'].capitalize())} "
                f"{esc(c['event_date'])}: {esc(c['detail'])}</p>"
                for c in self._corrections(conn, talk["id"])
            )
            + f"<p><a href='/toolbox/{talk['id']}.csv'>Download the "
            "attendance sheet (CSV)</a></p>"
            "<div class='card'><h2>Correct this talk</h2>"
            "<form method='post' "
            f"action='/toolbox/{talk['id']}/correct'>"
            f"<label>Talk date <input name='talk_date' "
            f"value='{esc(talk['talk_date'])}' required></label>"
            f"<label>Topic <input name='topic' "
            f"value='{esc(talk['topic'])}' required></label>"
            f"<label>Presenter <input name='presenter' "
            f"value='{esc(talk['presenter'])}' required></label>"
            f"<label>Notes <textarea name='notes'>"
            f"{esc(talk['notes'])}</textarea></label>"
            f"{ticks}"
            "<label>Reason for the correction "
            "<input name='reason' required></label>"
            "<button>Save the correction</button></form>"
            f"{withdraw_form}</div>"
        )
        return self.html("Toolbox talk", body)

    def toolbox_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        talk_id: str,
    ) -> Response:
        talk, missing_resp = self._talk_or_404(conn, talk_id)
        if talk is None:
            return cast(Response, missing_resp)
        errors: list[str] = []
        if talk["withdrawn"]:
            errors.append(
                f"This talk is withdrawn ({talk['withdraw_reason']}); "
                "restore it before correcting it. Nothing was saved."
            )
        topic, presenter, notes = self._talk_fields(f, errors)
        reason = f.get("reason", "").strip()
        if not reason:
            errors.append(
                "Reason for the correction is required — the "
                "history must say why the record changed."
            )
        # A mistyped talk date is correctable on the same form;
        # an absent field (an older form) keeps the recorded
        # date, a blank one is refused by name.
        talk_date = (
            f.get("talk_date", "").strip()
            if "talk_date" in f
            else str(talk["talk_date"])
        )
        if not talk_date:
            errors.append(
                "Talk date is required — it is never filled in; nothing was saved."
            )
        elif not self.valid_date(talk_date):
            errors.append(f"Talk date '{talk_date}' is not a valid YYYY-MM-DD date.")
        elif talk_date > self.today_fn().isoformat():
            errors.append(
                f"Talk date {talk_date} is after today "
                f"{self.today_fn().isoformat()}; a talk is recorded "
                "with who attended, so it cannot be dated in the "
                "future. Nothing was saved."
            )
        elif talk_date != talk["talk_date"]:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (talk["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, talk_date, "toolbox talk")
            if problem:
                errors.append(problem)
        rows = self._attendance(conn, talk["id"])
        # Attendance is corrected against the frozen expected
        # roster, keyed by the worker's current id where the worker
        # still exists and by the attendance row otherwise.
        key_by_employee: dict[str, int] = {}
        for r in rows:
            worker = conn.execute(
                "SELECT id FROM workers WHERE employee_id=?",
                (r["employee_id"],),
            ).fetchone()
            key_by_employee[r["employee_id"]] = (
                worker["id"] if worker is not None else r["id"]
            )
        present_keys = self._checked_attendees(
            conn, f, set(key_by_employee.values()), errors
        )
        recorded_present = {
            key_by_employee[r["employee_id"]] for r in rows if r["present"]
        }
        if talk_date != talk["talk_date"] and self.valid_date(talk_date):
            # Nobody stands present before they were hired: the
            # frozen roster was expected on the talk date, so
            # moving the date before a present worker's hire
            # date would strand their attendance there.
            for r in rows:
                if key_by_employee[r["employee_id"]] not in present_keys:
                    continue
                worker = conn.execute(
                    "SELECT full_name, hire_date FROM workers WHERE employee_id=?",
                    (r["employee_id"],),
                ).fetchone()
                if (
                    worker is not None
                    and worker["hire_date"]
                    and worker["hire_date"] > talk_date
                ):
                    errors.append(
                        f"{worker['full_name']} was hired "
                        f"{worker['hire_date']}, after the corrected "
                        f"talk date {talk_date}, so they cannot "
                        "stand present at a talk held before they "
                        "were hired; nothing was saved."
                    )
        if (
            not errors
            and talk_date == talk["talk_date"]
            and topic == talk["topic"]
            and presenter == talk["presenter"]
            and notes == talk["notes"]
            and present_keys == recorded_present
        ):
            errors.append(
                f"This talk already stands with topic '{topic}', "
                f"presenter '{presenter}' and the same attendance; "
                "a correction that changes nothing is refused and "
                "nothing was saved."
            )
        if topic:
            dup = self._duplicate_talk(
                conn,
                talk["site_id"],
                talk_date,
                topic,
                exclude_id=talk["id"],
            )
            if dup is not None:
                errors.append(
                    f"A talk on '{dup['topic']}' at this site on "
                    f"{talk_date} is already recorded "
                    f"(#{dup['id']}); nothing was saved."
                )
        if errors:
            return self.html(
                "Toolbox talk",
                "<h1>Toolbox talk</h1>" + self.errors_block(errors),
            )
        conn.execute(
            "UPDATE toolbox_talks SET talk_date=?,topic=?,presenter=?,"
            "notes=? WHERE id=?",
            (talk_date, topic, presenter, notes, talk["id"]),
        )
        for r in rows:
            conn.execute(
                "UPDATE toolbox_attendance SET present=? WHERE id=?",
                (
                    1 if key_by_employee[r["employee_id"]] in present_keys else 0,
                    r["id"],
                ),
            )
        present, missing, _pct = self._summary(self._attendance(conn, talk["id"]))
        # Name what the correction replaced, so a mistyped topic
        # or wrong presenter is not silently swapped for the new
        # words; the talk page and attendance CSV read this back.
        changed = "; ".join(
            f"{label} {talk[key]} -> {value}"
            for label, key, value in (
                ("talk_date", "talk_date", talk_date),
                ("topic", "topic", topic),
                ("presenter", "presenter", presenter),
                ("notes", "notes", notes),
            )
            if talk[key] != value
        )
        detail = f"{reason}; present {present} missing {missing}"
        if changed:
            detail += f"; {changed}"
        store.audit(
            conn,
            "toolbox_talk",
            talk["id"],
            "corrected",
            detail,
            on=self.today_fn(),
        )
        return self.redirect(f"/toolbox/{talk['id']}")
