"""Toolbox talk detail pages: correct, withdraw, restore, CSV."""

import csv
import io
from typing import cast

from .. import store
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell as _csv_safe


class ToolboxDetailMixin(PageMixin):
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
            f"<p><a href='/toolbox/{talk['id']}.csv'>Download the "
            "attendance sheet (CSV)</a></p>"
            "<div class='card'><h2>Correct this talk</h2>"
            "<form method='post' "
            f"action='/toolbox/{talk['id']}/correct'>"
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
        topic, presenter, notes = self._talk_fields(f, errors)
        reason = f.get("reason", "").strip()
        if not reason:
            errors.append(
                "Reason for the correction is required — the "
                "history must say why the record changed."
            )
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
        if topic:
            dup = self._duplicate_talk(
                conn,
                talk["site_id"],
                talk["talk_date"],
                topic,
                exclude_id=talk["id"],
            )
            if dup is not None:
                errors.append(
                    f"A talk on '{dup['topic']}' at this site on "
                    f"{talk['talk_date']} is already recorded "
                    f"(#{dup['id']}); nothing was saved."
                )
        if errors:
            return self.html(
                "Toolbox talk",
                "<h1>Toolbox talk</h1>" + self.errors_block(errors),
            )
        conn.execute(
            "UPDATE toolbox_talks SET topic=?,presenter=?,notes=? WHERE id=?",
            (topic, presenter, notes, talk["id"]),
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
        store.audit(
            conn,
            "toolbox_talk",
            talk["id"],
            "corrected",
            f"{reason}; present {present} missing {missing}",
        )
        return self.redirect(f"/toolbox/{talk['id']}")

    def toolbox_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        talk_id: str,
        action: str,
    ) -> Response:
        talk, missing_resp = self._talk_or_404(conn, talk_id)
        if talk is None:
            return cast(Response, missing_resp)
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if not reason:
            errors.append(f"{action.capitalize()} reason is required.")
        if action == "withdraw" and talk["withdrawn"]:
            errors.append(
                "This talk is already withdrawn — "
                f"{talk['withdraw_reason']}; nothing was saved."
            )
        if action == "restore" and not talk["withdrawn"]:
            errors.append(
                "This talk is not withdrawn, so there is nothing "
                "to restore; nothing was saved."
            )
        if action == "restore" and talk["withdrawn"]:
            # The same talk may have been recorded again while this
            # one was withdrawn; restoring would count it twice.
            dup = self._duplicate_talk(
                conn,
                talk["site_id"],
                talk["talk_date"],
                talk["topic"],
                exclude_id=talk["id"],
            )
            if dup is not None:
                errors.append(
                    f"A talk on '{dup['topic']}' at this site on "
                    f"{talk['talk_date']} is already recorded "
                    f"(#{dup['id']}); restoring this one would count "
                    "the talk and its attendance twice, so nothing "
                    "was saved. Withdraw that talk first if this "
                    "sheet is the right one."
                )
        if errors:
            return self.html(
                "Toolbox talk",
                "<h1>Toolbox talk</h1>" + self.errors_block(errors),
                "400 Bad Request",
            )
        if action == "withdraw":
            conn.execute(
                "UPDATE toolbox_talks SET withdrawn=1,withdraw_reason=? WHERE id=?",
                (reason, talk["id"]),
            )
        else:
            conn.execute(
                "UPDATE toolbox_talks SET withdrawn=0,withdraw_reason='' WHERE id=?",
                (talk["id"],),
            )
        store.audit(
            conn,
            "toolbox_talk",
            talk["id"],
            "withdrawn" if action == "withdraw" else "restored",
            reason,
        )
        return self.redirect(f"/toolbox/{talk['id']}")

    def toolbox_csv(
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
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "talk_date",
                "site",
                "topic",
                "presenter",
                "employee_id",
                "full_name",
                "attendance",
            ]
        )
        for r in self._attendance(conn, talk["id"]):
            writer.writerow(
                [
                    talk["talk_date"],
                    _csv_safe(talk["site_name"]),
                    _csv_safe(talk["topic"]),
                    _csv_safe(talk["presenter"]),
                    _csv_safe(r["employee_id"]),
                    _csv_safe(r["full_name"]),
                    "present" if r["present"] else "missing",
                ]
            )
        return self.download(
            f"toolbox-{talk['talk_date']}-{talk['id']}.csv", buf.getvalue()
        )
