"""Emergency drill actions: findings, conversion to corrective
actions, correction, withdraw/restore and CSV export.  Split
from drills.py by job; DrillsMixin inherits this.
"""

from typing import cast

from .. import store
from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Response,
    Row,
    interval_days_value,
)
from .drills_correct import DRILL_KINDS
from .drills_csv import csv_cell, missing, next_due
from .drills_muster import DrillsMusterMixin

__all__ = ["DRILL_KINDS", "DrillsActionsMixin", "csv_cell", "missing", "next_due"]


class DrillsActionsMixin(DrillsMusterMixin):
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
            # Decimal digits in any script count and leading zeros
            # are padding, not size; a superscript is a digit
            # int() cannot read.
            if not value.isdecimal() or interval_days_value(value) > 999_999_999:
                errors.append(
                    f"{key} '{value}' is not a whole number; enter the "
                    "count as measured — it is never filled in for you."
                )
        if not errors:
            if interval_days_value(values["evacuation_seconds"]) < 1:
                errors.append(
                    "evacuation_seconds is 0; enter how long the "
                    "evacuation took — nobody evacuates in no time. "
                    "Accounted 0 stays allowed: nobody accounted is "
                    "a real alarm."
                )
            if interval_days_value(values["expected_headcount"]) < 1:
                errors.append(
                    "expected_headcount is 0; enter how many people "
                    "were expected at the assembly point."
                )
            if interval_days_value(values["accounted_headcount"]) > interval_days_value(
                values["expected_headcount"]
            ):
                errors.append(
                    f"accounted_headcount {values['accounted_headcount']} "
                    f"is more than expected_headcount "
                    f"{values['expected_headcount']}; accounted cannot "
                    "exceed expected — check the headcount."
                )
        return errors

    def _due_before_drill_error(self, d: Row, due: str) -> str | None:
        # A finding cannot be due before the drill that found
        # it (the year typed one early): it would read overdue
        # from before the drill was held. Due on the drill
        # date itself is fine.
        if due and self.valid_date(due) and due < str(d["drill_date"]):
            return (
                f"due_date {due} is before the drill date "
                f"{d['drill_date']}; a finding from this drill "
                "cannot be due before the drill was held."
            )
        return None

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
        problem = self._due_before_drill_error(d, due)
        if problem:
            errors.append(problem)
        if finding and owner and self.valid_date(due):
            problem = self._finding_duplicate_error(conn, d, finding, owner, due)
            if problem:
                errors.append(problem)
        if errors:
            return self._drill_refusal(d, errors)
        conn.execute(
            "INSERT INTO drill_findings(drill_id, finding, owner, "
            "due_date) VALUES(?,?,?,?)",
            (d["id"], finding, owner, due),
        )
        return self.redirect(f"/drills/{d['id']}")

    def _finding_duplicate_error(
        self,
        conn: Connection,
        d: Row,
        finding: str,
        owner: str,
        due: str,
        exclude_id: object = None,
    ) -> str | None:
        # One shared door for recording and correcting a finding:
        # the same finding, owner and due date, however spelled,
        # is the same work and is never counted twice.
        existing = next(
            (
                row
                for row in conn.execute(
                    "SELECT id, finding, owner FROM drill_findings "
                    "WHERE drill_id=? AND due_date=?",
                    (d["id"], due),
                ).fetchall()
                if row["id"] != exclude_id
                and identity_key(row["finding"]) == identity_key(finding)
                and identity_key(row["owner"]) == identity_key(owner)
            ),
            None,
        )
        if existing is None:
            return None
        return (
            f"Finding '{existing['finding']}' for "
            f"'{existing['owner']}' due {due} is already "
            "recorded for this drill, however it is spelled; "
            "it is not counted twice."
        )

    def _drill_finding_correct(self, conn: Connection, d: Row, f: Fields) -> Response:
        finding = f.get("finding", "").strip()
        owner = f.get("owner", "").strip()
        due = f.get("due_date", "").strip()
        standing = conn.execute(
            "SELECT * FROM drill_findings WHERE id=? AND drill_id=?",
            (f.get("finding_id", ""), d["id"]),
        ).fetchone()
        reason, actor, event_date, errors = self._withdraw_fields(f)
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (("finding", finding), ("owner", owner), ("due_date", due))
            if not v
        ]
        if standing is None:
            errors.insert(0, "That finding is not recorded for this drill.")
        elif standing["action_id"]:
            action = conn.execute(
                "SELECT title FROM actions WHERE id=?", (standing["action_id"],)
            ).fetchone()
            errors.append(
                "That finding is already converted to corrective "
                f"action '{action['title'] if action else standing['action_id']}'; "
                "correct the action on its screen instead, so the "
                "finding and the work stay linked. Nothing was saved."
            )
        if due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        problem = self._due_before_drill_error(d, due)
        if problem:
            errors.append(problem)
        if standing is not None and not standing["action_id"]:
            if (
                finding == standing["finding"]
                and owner == standing["owner"]
                and due == standing["due_date"]
            ):
                errors.append(
                    f"Finding '{standing['finding']}' already stands "
                    "with these values; a correction that changes "
                    "nothing is not recorded."
                )
            elif finding and owner and self.valid_date(due):
                problem = self._finding_duplicate_error(
                    conn, d, finding, owner, due, exclude_id=standing["id"]
                )
                if problem:
                    errors.append(problem)
        if errors or standing is None:
            return self._drill_refusal(d, errors)
        note = (
            f"Finding corrected {event_date} by {actor}: {reason} "
            f"('{standing['finding']}' for '{standing['owner']}' due "
            f"{standing['due_date']} to '{finding}' for '{owner}' due {due})."
        )
        conn.execute(
            "UPDATE drill_findings SET finding=?, owner=?, due_date=? WHERE id=?",
            (finding, owner, due, standing["id"]),
        )
        conn.execute(
            "UPDATE emergency_drills SET correction_note=? WHERE id=?",
            ((d["correction_note"] + " " + note).strip(), d["id"]),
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
        problem = self._due_before_drill_error(d, due)
        if problem:
            errors.append(problem)
        if self.valid_date(due):
            # Same site-life rule as creating the action by hand
            # or converting a hazard report: an action due after
            # the site closed would stand open at a closed site,
            # never faced at closure. Due on the closure day
            # itself stands.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (d["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, due, "corrective action")
            if problem:
                errors.append(problem)
        duplicate_action = None
        if title and owner and self.valid_date(due):
            # Converting into an identical open action (same title,
            # site, owner and due date) would count the same work
            # twice, exactly as creating it by hand would; the same
            # separate-work tick and reason are required here.
            duplicate_action = self.find_duplicate_action(
                conn, title, owner, d["site_id"], due
            )
            if duplicate_action is not None:
                confirm = f.get("confirm_duplicate_action", "")
                if confirm not in ("", "1"):
                    errors.append(
                        "The separate-work confirmation box was sent as "
                        f"'{confirm}'; only a ticked box confirms the "
                        "action is genuinely separate work. Nothing was "
                        "saved."
                    )
                elif confirm != "1":
                    errors.append(
                        "An identical open action already exists "
                        f"(action #{duplicate_action['id']}: same "
                        "title, site, owner and due date). Nothing "
                        "was saved. If this is genuinely separate "
                        "work, tick the confirmation and write why."
                    )
                elif not f.get("duplicate_action_reason", "").strip():
                    errors.append(
                        "A reason is required to convert a finding "
                        "into a second identical action: write why it "
                        "is separate work."
                    )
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
        if duplicate_action is not None:
            store.audit(
                conn,
                "action",
                cur.lastrowid,
                "separate action confirmed",
                f"Identical to open action "
                f"#{duplicate_action['id']}; converted as "
                "separate because: " + f["duplicate_action_reason"].strip(),
                on=self.today_fn(),
            )
        return self.redirect(f"/drills/{d['id']}")

    def _identical_live_drill(
        self,
        conn: Connection,
        *,
        exclude_pk: object,
        drill_id: str,
        site_id: object,
        drill_date: str,
        kind: str,
        conducted_by: str,
        scenario: str,
        assembly_point: str,
        evacuation_seconds: int,
        expected_headcount: int,
        accounted_headcount: int,
        cadence_days: int,
        notes: str,
    ) -> Row | None:
        # The identical live drill under a new id, restored, or
        # corrected into standing values is the same muster entered
        # twice: it would double the live-drill count. A withdrawn
        # drill does not block.
        for other in conn.execute(
            "SELECT * FROM emergency_drills WHERE site_id=? "
            "AND drill_date=? AND withdrawn=0 ORDER BY id",
            (site_id, drill_date),
        ):
            if other["id"] == exclude_pk:
                continue
            if str(other["drill_id"]).lower() == drill_id.lower():
                continue
            if (
                identity_key(str(other["kind"])) == identity_key(kind)
                and identity_key(str(other["conducted_by"]))
                == identity_key(conducted_by)
                and identity_key(str(other["scenario"])) == identity_key(scenario)
                and identity_key(str(other["assembly_point"]))
                == identity_key(assembly_point)
                and int(other["evacuation_seconds"]) == evacuation_seconds
                and int(other["expected_headcount"]) == expected_headcount
                and int(other["accounted_headcount"]) == accounted_headcount
                and int(other["cadence_days"]) == cadence_days
                and identity_key(str(other["notes"] or "")) == identity_key(notes)
            ):
                return cast(Row, other)
        return None

    @staticmethod
    def _identical_drill_error(other: Row) -> str:
        return (
            f"This drill is already recorded as {other['drill_id']} "
            "with the same site, date, kind, conductor, scenario, "
            "assembly point, counts, cadence and notes; the same "
            "drill is never recorded twice. Nothing was saved."
        )
