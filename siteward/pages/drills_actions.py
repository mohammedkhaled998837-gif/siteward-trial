"""Emergency drill actions: findings, conversion to corrective
actions, correction, withdraw/restore and CSV export.  Split
from drills.py by job; DrillsMixin inherits this.
"""

from typing import cast

from .common import Connection, Fields, Response, Row
from .drills_csv import DrillsCsvMixin, csv_cell, missing, next_due

__all__ = ["DrillsActionsMixin", "csv_cell", "missing", "next_due"]


class DrillsActionsMixin(DrillsCsvMixin):
    def _drill(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT d.*, s.name AS site_name FROM emergency_drills d "
                "JOIN sites s ON s.id=d.site_id WHERE d.id=?",
                (pk,),
            ).fetchone(),
        )

    def _finding_rows(self, conn: Connection, drill_pk: object) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT f.*, a.status AS action_status, a.title AS action_title "
                "FROM drill_findings f "
                "LEFT JOIN actions a ON a.id=f.action_id "
                "WHERE f.drill_id=? ORDER BY f.due_date, f.id",
                (drill_pk,),
            ).fetchall(),
        )

    @staticmethod
    def _finding_overdue(finding: Row, today: str) -> bool:
        if finding["due_date"] >= today:
            return False
        return bool(finding["action_status"] != "closed")

    def _counts_errors(self, values: dict[str, str]) -> list[str]:
        errors = []
        for key in ("evacuation_seconds", "expected_headcount", "accounted_headcount"):
            value = values[key]
            if not value.isdigit() or len(value.lstrip("0")) > 9:
                errors.append(
                    f"{key} '{value}' is not a whole number; enter the "
                    "count as measured — it is never filled in for you."
                )
        if not errors:
            if int(values["expected_headcount"]) < 1:
                errors.append(
                    "expected_headcount is 0; enter how many people "
                    "were expected at the assembly point."
                )
            if int(values["accounted_headcount"]) > int(values["expected_headcount"]):
                errors.append(
                    f"accounted_headcount {values['accounted_headcount']} "
                    f"is more than expected_headcount "
                    f"{values['expected_headcount']}; accounted cannot "
                    "exceed expected — check the headcount."
                )
        return errors

    def _drill_refusal(self, d: Row, errors: list[str]) -> Response:
        return self.html(
            "Emergency drill",
            self.errors_block(errors)
            + f"<p><a href='/drills/{d['id']}'>Back to drill</a></p>",
        )

    def _drill_finding(self, conn: Connection, d: Row, f: Fields) -> Response:
        finding = f.get("finding", "").strip()
        owner = f.get("owner", "").strip()
        due = f.get("due_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (("finding", finding), ("owner", owner), ("due_date", due))
            if not v
        ]
        if due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        if finding and owner and self.valid_date(due):
            existing = conn.execute(
                "SELECT id FROM drill_findings WHERE drill_id=? "
                "AND lower(finding)=lower(?) AND lower(owner)=lower(?) "
                "AND due_date=?",
                (d["id"], finding, owner, due),
            ).fetchone()
            if existing is not None:
                errors.append(
                    "That finding, owner and due date are already "
                    "recorded for this drill; it is not counted twice."
                )
        if errors:
            return self._drill_refusal(d, errors)
        conn.execute(
            "INSERT INTO drill_findings(drill_id, finding, owner, "
            "due_date) VALUES(?,?,?,?)",
            (d["id"], finding, owner, due),
        )
        return self.redirect(f"/drills/{d['id']}")

    def _drill_convert(self, conn: Connection, d: Row, f: Fields) -> Response:
        title = f.get("title", "").strip()
        owner = f.get("owner", "").strip()
        due = f.get("due_date", "").strip()
        finding = conn.execute(
            "SELECT * FROM drill_findings WHERE id=? AND drill_id=?",
            (f.get("finding_id", ""), d["id"]),
        ).fetchone()
        errors = []
        if finding is None:
            errors.append("That finding is not recorded for this drill.")
        elif finding["action_id"]:
            action = conn.execute(
                "SELECT title FROM actions WHERE id=?", (finding["action_id"],)
            ).fetchone()
            errors.append(
                "That finding is already converted to corrective "
                f"action '{action['title'] if action else finding['action_id']}'; "
                "converting again would count the work twice."
            )
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (("title", title), ("owner", owner), ("due_date", due))
            if not v
        ]
        if due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        if errors or finding is None:
            return self._drill_refusal(d, errors)
        cur = conn.execute(
            "INSERT INTO actions(title, description, site_id, owner, "
            "due_date, drill_finding_id, created_date) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                title,
                (
                    f"From {d['kind']} drill {d['drill_id']} "
                    f"({d['drill_date']}): {finding['finding']}"
                ),
                d["site_id"],
                owner,
                due,
                finding["id"],
                self.today_fn().isoformat(),
            ),
        )
        conn.execute(
            "UPDATE drill_findings SET action_id=? WHERE id=?",
            (cur.lastrowid, finding["id"]),
        )
        conn.execute(
            "INSERT INTO action_history(action_id, event_date, event, "
            "detail) VALUES(?,?,?,?)",
            (
                cur.lastrowid,
                self.today_fn().isoformat(),
                "created",
                f"Converted from drill finding in {d['drill_id']}.",
            ),
        )
        return self.redirect(f"/drills/{d['id']}")

    def _drill_correct(self, conn: Connection, d: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "evacuation_seconds",
                "expected_headcount",
                "accounted_headcount",
            )
        }
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = self._counts_errors(values)
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if errors:
            return self._drill_refusal(d, errors)
        note = (
            f"Corrected {event_date} by {actor}: {reason} "
            f"(evacuation {d['evacuation_seconds']} to "
            f"{values['evacuation_seconds']} seconds, expected "
            f"{d['expected_headcount']} to {values['expected_headcount']}, "
            f"accounted {d['accounted_headcount']} to "
            f"{values['accounted_headcount']})."
        )
        conn.execute(
            "UPDATE emergency_drills SET evacuation_seconds=?, "
            "expected_headcount=?, accounted_headcount=?, "
            "correction_note=? WHERE id=?",
            (
                int(values["evacuation_seconds"]),
                int(values["expected_headcount"]),
                int(values["accounted_headcount"]),
                (d["correction_note"] + " " + note).strip(),
                d["id"],
            ),
        )
        return self.redirect(f"/drills/{d['id']}")

    def _drill_withdraw(
        self, conn: Connection, d: Row, f: Fields, form: str
    ) -> Response:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if form == "withdraw" and d["withdrawn"]:
            errors.append(f"Drill {d['drill_id']} is already withdrawn.")
        if form == "restore" and not d["withdrawn"]:
            errors.append(f"Drill {d['drill_id']} is not withdrawn.")
        if errors:
            return self._drill_refusal(d, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE emergency_drills SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", d["id"]),
            )
        else:
            conn.execute(
                "UPDATE emergency_drills SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (d["id"],),
            )
        return self.redirect(f"/drills/{d['id']}")

    # -- named muster headcount ------------------------------------------
    def _muster_rows(self, conn: Connection, drill_pk: object) -> list[Row]:
        rows = conn.execute(
            "SELECT * FROM drill_muster WHERE drill_id=? "
            "ORDER BY muster_point, person_name, id",
            (drill_pk,),
        ).fetchall()
        return list(rows)

    def _muster_entry(self, conn: Connection, d: Row, f: Fields) -> Row | None:
        entry_id = f.get("entry_id", "").strip()
        if not entry_id.isdigit() or len(entry_id.lstrip("0")) > 18:
            return None
        row = conn.execute(
            "SELECT * FROM drill_muster WHERE id=? AND drill_id=?",
            (int(entry_id), d["id"]),
        ).fetchone()
        return cast("Row | None", row)

    def _muster_add(self, conn: Connection, d: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "person_name",
                "muster_point",
                "status",
                "counted_by",
                "counted_at",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in values.items()
            if not v and k != "status"
        ]
        if values["status"] not in ("accounted", "missing"):
            errors.append(
                f"status '{values['status']}' is not chosen; choose "
                "accounted or missing — nobody is assumed accounted."
            )
        counted_at = values["counted_at"]
        if counted_at and not (
            len(counted_at) == 5
            and counted_at[2] == ":"
            and counted_at[:2].isdigit()
            and counted_at[3:].isdigit()
            and int(counted_at[:2]) < 24
            and int(counted_at[3:]) < 60
        ):
            errors.append(
                f"counted_at '{counted_at}' is not a HH:MM time; enter "
                "the time the headcount was taken, as counted."
            )
        if values["person_name"]:
            existing = conn.execute(
                "SELECT person_name, muster_point FROM drill_muster "
                "WHERE drill_id=? AND withdrawn=0 "
                "AND lower(person_name)=lower(?)",
                (d["id"], values["person_name"]),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"'{existing['person_name']}' is already on this "
                    f"drill's muster at {existing['muster_point']}; the "
                    "same person is not counted twice — correct that "
                    "entry instead."
                )
        if errors:
            return self._drill_refusal(d, errors)
        conn.execute(
            "INSERT INTO drill_muster(drill_id, person_name, muster_point, "
            "status, counted_by, counted_at) VALUES(?,?,?,?,?,?)",
            (
                d["id"],
                values["person_name"],
                values["muster_point"],
                values["status"],
                values["counted_by"],
                counted_at,
            ),
        )
        return self.redirect(f"/drills/{d['id']}")

    def _muster_transition(
        self, conn: Connection, d: Row, f: Fields, form: str
    ) -> Response:
        entry = self._muster_entry(conn, d, f)
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        status = f.get("status", "").strip()
        errors = []
        if entry is None:
            errors.append("That muster entry is not recorded for this drill.")
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if form == "muster_correct" and status not in ("accounted", "missing"):
            errors.append(
                f"status '{status}' is not chosen; choose accounted or missing."
            )
        if entry is not None:
            if form == "muster_correct" and entry["withdrawn"]:
                errors.append(
                    f"'{entry['person_name']}' is withdrawn from this "
                    "muster; restore the entry before correcting it."
                )
            if form == "muster_withdraw" and entry["withdrawn"]:
                errors.append(f"'{entry['person_name']}' is already withdrawn.")
            if form == "muster_restore" and not entry["withdrawn"]:
                errors.append(f"'{entry['person_name']}' is not withdrawn.")
            if form == "muster_restore":
                clash = conn.execute(
                    "SELECT muster_point FROM drill_muster WHERE drill_id=? "
                    "AND withdrawn=0 AND lower(person_name)=lower(?)",
                    (d["id"], entry["person_name"]),
                ).fetchone()
                if clash is not None:
                    errors.append(
                        f"'{entry['person_name']}' is already counted at "
                        f"{clash['muster_point']}; restoring would count "
                        "the same person twice."
                    )
        if errors or entry is None:
            return self._drill_refusal(d, errors)
        if form == "muster_correct":
            note = (
                f"Corrected {event_date} by {actor}: {reason} "
                f"({entry['status']} -> {status})."
            )
            conn.execute(
                "UPDATE drill_muster SET status=?, history=? WHERE id=?",
                (status, (entry["history"] + " " + note).strip(), entry["id"]),
            )
        elif form == "muster_withdraw":
            conn.execute(
                "UPDATE drill_muster SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", entry["id"]),
            )
        else:
            conn.execute(
                "UPDATE drill_muster SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (entry["id"],),
            )
        return self.redirect(f"/drills/{d['id']}")
