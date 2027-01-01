"""Toolbox talk pages: topic, attendance, who is missing.

A toolbox talk is the manager's own record of a short safety
briefing: the site, the date, the topic, who presented it, and
which of the site's expected roster attended. The expected roster
is frozen into the attendance rows when the talk is recorded, so
"who was missing" stays true to that day even after workers move
sites or leave. No frequency, duration or topic is prescribed by
the program; the instruction duty behind the record is
29 CFR 1926.21(b)(2).
"""

from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from typing import cast

from .. import importing, store
from .common import Connection, Fields, Files, Response, Row, esc
from .toolbox_detail import ToolboxDetailMixin

identity_key = cast(Callable[[object], str], importing.identity_key)


class ToolboxMixin(ToolboxDetailMixin):
    # CorrectRecordsMixin provides these earlier in the SitewardApp MRO.
    @staticmethod
    def _too_long(label: str, value: str, limit: int) -> str | None: ...

    @staticmethod
    def _control_char(
        label: str, value: str, long_text: bool = False
    ) -> str | None: ...

    # -- roster ---------------------------------------------------------
    def _expected_roster(
        self, conn: Connection, site_id: int, talk_date: str
    ) -> list[Row]:
        """Workers expected at a talk at this site on this date:
        assigned to the site, hired on or before the date (a blank
        hire date is unknown, not a reason to drop them), and not
        with a company whose engagement ended before the date."""
        return conn.execute(
            "SELECT w.id, w.employee_id, w.full_name FROM workers w "
            "WHERE w.site_id=? AND (w.hire_date='' OR w.hire_date<=?) "
            "AND NOT EXISTS (SELECT 1 FROM companies c "
            "WHERE c.id=w.company_id AND c.ended_date<>'' "
            "AND c.ended_date<?) "
            "ORDER BY w.full_name, w.employee_id",
            (site_id, talk_date, talk_date),
        ).fetchall()

    def _attendance(self, conn: Connection, talk_id: int) -> list[Row]:
        return conn.execute(
            "SELECT * FROM toolbox_attendance WHERE talk_id=? "
            "ORDER BY full_name, employee_id",
            (talk_id,),
        ).fetchall()

    @staticmethod
    def _summary(rows: list[Row]) -> tuple[int, int, str]:
        present = sum(1 for r in rows if r["present"])
        total = len(rows)
        # Decimal, two places: 3 of 4 is 75.00%, never 75.0%.
        if total:
            value = (Decimal(present) * 100 / total).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            pct = f"{value}%"
        else:
            pct = "—"
        return present, total - present, pct

    def _checked_attendees(
        self,
        conn: Connection,
        fields: Fields,
        expected_ids: set[int],
        errors: list[str],
    ) -> set[int]:
        """Worker ids ticked present, refusing by name anyone ticked
        who is not on the expected roster and any tick value the
        form never offered."""
        present: set[int] = set()
        for key, value in fields.items():
            if not key.startswith("attendee_"):
                continue
            raw = key[len("attendee_") :]
            if value != "1":
                errors.append(
                    f"Attendance tick '{value}' for {key} is not a "
                    "value the form offered; nothing was saved."
                )
                continue
            if not raw.isdigit() or int(raw) not in expected_ids:
                worker = None
                if raw.isdigit():
                    worker = conn.execute(
                        "SELECT full_name, employee_id FROM workers WHERE id=?",
                        (int(raw),),
                    ).fetchone()
                who = (
                    f"{worker['full_name']} ({worker['employee_id']})"
                    if worker is not None
                    else key
                )
                errors.append(
                    f"{who} is not expected at this talk (not on "
                    "the site roster for the talk date), so they "
                    "cannot be marked present; nothing was saved."
                )
                continue
            present.add(int(raw))
        return present

    def _talk_fields(self, fields: Fields, errors: list[str]) -> tuple[str, str, str]:
        topic = fields.get("topic", "").strip()
        presenter = fields.get("presenter", "").strip()
        notes = fields.get("notes", "").strip()
        if not topic:
            errors.append("Topic is required — it is never filled in.")
        if not presenter:
            errors.append("Presenter is required — it is never filled in.")
        for label, value, limit in (
            ("Topic", topic, 300),
            ("Presenter", presenter, 300),
            ("Notes", notes, 10000),
        ):
            problem = self._too_long(label, value, limit) or self._control_char(
                label, value, long_text=(label == "Notes")
            )
            if problem:
                errors.append(problem)
        return topic, presenter, notes

    def _duplicate_talk(
        self,
        conn: Connection,
        site_id: int,
        talk_date: str,
        topic: str,
        exclude_id: int | None = None,
    ) -> Row | None:
        for row in conn.execute(
            "SELECT id, topic FROM toolbox_talks WHERE site_id=? "
            "AND talk_date=? AND withdrawn=0 ORDER BY id",
            (site_id, talk_date),
        ):
            if row["id"] == exclude_id:
                continue
            if identity_key(row["topic"]) == identity_key(topic):
                return cast(Row, row)
        return None

    # -- list + record ----------------------------------------------------
    def toolbox(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._toolbox_record(conn, f)
        site_raw = q.get("site", "")
        talk_date = q.get("date", "")
        body = (
            "<h1>Toolbox talks</h1>"
            "<p>Short safety briefings at a site: the topic, who "
            "presented it, who attended, and who from the site "
            "roster was missing. The program prescribes no "
            "frequency or topic; the instruction duty behind the "
            "record is 29 CFR 1926.21(b)(2).</p>"
        )
        total = conn.execute("SELECT COUNT(*) FROM toolbox_talks").fetchone()[0]
        talks = conn.execute(
            "SELECT t.*, s.name AS site_name FROM toolbox_talks t "
            "JOIN sites s ON s.id=t.site_id "
            "ORDER BY t.talk_date DESC, t.id DESC LIMIT 100"
        ).fetchall()
        if talks:
            rows = ""
            for t in talks:
                present, missing, pct = self._summary(self._attendance(conn, t["id"]))
                state = (
                    f"withdrawn — {esc(t['withdraw_reason'])}"
                    if t["withdrawn"]
                    else "recorded"
                )
                rows += (
                    f"<tr><td>{esc(t['talk_date'])}</td>"
                    f"<td>{esc(t['site_name'])}</td>"
                    f"<td><a href='/toolbox/{t['id']}'>"
                    f"{esc(t['topic'])}</a></td>"
                    f"<td>{esc(t['presenter'])}</td>"
                    f"<td>Present {present} of {present + missing} "
                    f"({pct}); missing {missing}</td>"
                    f"<td>{state}</td></tr>"
                )
            body += (
                f"<div class='card'><h2>Recorded talks</h2>"
                f"<p class='small'>Showing latest {len(talks)} of "
                f"{total}.</p><table><tr><th>Date</th><th>Site</th>"
                "<th>Topic</th><th>Presenter</th><th>Attendance</th>"
                f"<th>State</th></tr>{rows}</table></div>"
            )
        body += (
            "<div class='card'><h2>Record a talk</h2>"
            "<form method='get' action='/toolbox'>"
            "<label>Site <select name='site'>"
            f"{self.site_options(conn, site_raw, choose=True)}</select></label>"
            "<label>Talk date <input name='date' type='date' "
            f"value='{esc(talk_date)}'></label>"
            "<button>Show the expected roster</button></form>"
        )
        site = None
        if site_raw.isdigit():
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (int(site_raw),)
            ).fetchone()
        if site is not None and self.valid_date(talk_date):
            roster = self._expected_roster(conn, site["id"], talk_date)
            ticks = "".join(
                f"<label><input type='checkbox' "
                f"name='attendee_{w['id']}' value='1'> "
                f"{esc(w['full_name'])} ({esc(w['employee_id'])})"
                "</label>"
                for w in roster
            )
            body += (
                f"<p>Expected at <b>{esc(site['name'])}</b> on "
                f"{esc(talk_date)}: {len(roster)} worker(s). Tick "
                "who attended; everyone else expected is recorded "
                "as missing.</p>"
                "<form method='post' action='/toolbox'>"
                f"<input type='hidden' name='site_id' "
                f"value='{site['id']}'>"
                f"<input type='hidden' name='talk_date' "
                f"value='{esc(talk_date)}'>"
                "<label>Topic <input name='topic' required></label>"
                "<label>Presenter <input name='presenter' "
                "required></label>"
                "<label>Notes (key points, questions raised) "
                "<textarea name='notes'></textarea></label>"
                f"{ticks}<button>Record the talk</button></form>"
            )
        elif site_raw or talk_date:
            body += (
                "<div class='warn'>Choose a site and a valid talk "
                "date to see who is expected; no roster is shown "
                "for a blank or invalid choice.</div>"
            )
        body += "</div>"
        return self.html("Toolbox talks", body)

    def _toolbox_record(self, conn: Connection, f: Fields) -> Response:
        errors: list[str] = []
        site = None
        if f.get("site_id", "").isdigit():
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (int(f["site_id"]),)
            ).fetchone()
        if site is None:
            errors.append("Choose a site — it is never filled in.")
        talk_date = f.get("talk_date", "").strip()
        if not talk_date:
            errors.append("Talk date is required — it is never filled in.")
        elif not self.valid_date(talk_date):
            errors.append(f"Talk date '{talk_date}' is not a valid YYYY-MM-DD date.")
        elif talk_date > self.today_fn().isoformat():
            errors.append(
                f"Talk date {talk_date} is after today "
                f"{self.today_fn().isoformat()}; a talk is recorded "
                "with who attended, so it cannot be dated in the "
                "future. Nothing was saved."
            )
        topic, presenter, notes = self._talk_fields(f, errors)
        roster: list[Row] = []
        present: set[int] = set()
        if site is not None and self.valid_date(talk_date):
            problem = self.lifecycle_error(site, talk_date, "toolbox talk")
            if problem:
                errors.append(problem)
            roster = self._expected_roster(conn, site["id"], talk_date)
            present = self._checked_attendees(
                conn, f, {w["id"] for w in roster}, errors
            )
            if topic:
                dup = self._duplicate_talk(conn, site["id"], talk_date, topic)
                if dup is not None:
                    errors.append(
                        f"A talk on '{dup['topic']}' at this site on "
                        f"{talk_date} is already recorded "
                        f"(#{dup['id']}); the same talk is not "
                        "recorded twice. Correct that record "
                        "instead; nothing was saved."
                    )
        if errors or site is None:
            return self.html(
                "Toolbox talks",
                "<h1>Toolbox talks</h1>" + self.errors_block(errors),
            )
        cur = conn.execute(
            "INSERT INTO toolbox_talks(site_id,talk_date,topic,"
            "presenter,notes,created_date) VALUES(?,?,?,?,?,?)",
            (
                site["id"],
                talk_date,
                topic,
                presenter,
                notes,
                self.today_fn().isoformat(),
            ),
        )
        talk_id = int(cur.lastrowid or 0)
        for w in roster:
            conn.execute(
                "INSERT INTO toolbox_attendance(talk_id,employee_id,"
                "full_name,present) VALUES(?,?,?,?)",
                (
                    talk_id,
                    w["employee_id"],
                    w["full_name"],
                    1 if w["id"] in present else 0,
                ),
            )
        present_n, missing_n, _pct = self._summary(self._attendance(conn, talk_id))
        store.audit(
            conn,
            "toolbox_talk",
            talk_id,
            "recorded",
            f"{talk_date} {site['name']} topic {topic!r} "
            f"present {present_n} missing {missing_n}",
            on=self.today_fn(),
        )
        return self.redirect(f"/toolbox/{talk_id}")

    # -- detail, correct, withdraw, restore, CSV --------------------------
