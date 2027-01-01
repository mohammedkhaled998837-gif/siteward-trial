"""Safety committee correction actions.

Split from committee_actions.py by job (direction-2340); moved
verbatim, CommitteeActionsMixin inherits this.
"""

from .. import store
from ..importing_common import identity_key
from .committee_common import (
    CommitteeCommonMixin,
    _empty_field_errors,
    _identical_live_meeting,
    _identical_meeting_error,
)
from .common import Connection, Fields, Response, Row


def _decision_clash(
    conn: Connection,
    meeting_id: object,
    decision: str,
    owner: str,
    due: str,
    exclude_id: object = None,
) -> bool:
    """A standing decision with the same text, owner and due date,
    however respelled, is the same decision."""
    rows = conn.execute(
        "SELECT id, decision, owner FROM committee_decisions "
        "WHERE meeting_id=? AND due_date=?",
        (meeting_id, due),
    ).fetchall()
    return any(
        row["id"] != exclude_id
        and identity_key(str(row["decision"])) == identity_key(decision)
        and identity_key(str(row["owner"])) == identity_key(owner)
        for row in rows
    )


def _due_before_meeting_error(m: Row, due: str) -> str | None:
    """Work decided at a meeting cannot be due before that meeting:
    it would read overdue from before the decision existed (a year
    typed one early). Due on the meeting date itself is fine."""
    if due and due < str(m["meeting_date"]):
        return (
            f"due_date {due} is before the meeting date "
            f"{m['meeting_date']}; work decided at this meeting "
            "cannot be due before the meeting was held."
        )
    return None


class CommitteeCorrectMixin(CommitteeCommonMixin):
    def _committee_correct_chair(self, conn: Connection, m: Row, f: Fields) -> Response:
        chair = f.get("chair", "").strip()
        reason = f.get("reason", "").strip()
        errors = _empty_field_errors((("chair", chair), ("reason", reason)))
        if chair and chair == str(m["chair"]):
            errors.append(
                f"Chair is already recorded as '{chair}'; nothing was changed."
            )
        elif chair and not m["withdrawn"]:
            # Correcting the chair into a copy of a standing live
            # meeting would count the same meeting twice.
            other = _identical_live_meeting(
                conn,
                m["site_id"],
                str(m["meeting_date"]),
                chair,
                int(m["cadence_days"]),
                str(m["notes"] or ""),
                exclude_id=m["id"],
            )
            if other is not None:
                errors.append(_identical_meeting_error(other))
        if errors:
            return self._committee_refusal(m, errors)
        conn.execute(
            "UPDATE committee_meetings SET chair=? WHERE id=?",
            (chair, m["id"]),
        )
        store.audit(
            conn,
            "committee_meeting",
            m["id"],
            "chair_corrected",
            f"chair {m['chair']} -> {chair}; {reason}",
            on=self.today_fn(),
        )
        return self.redirect(f"/committee/{m['id']}")

    def _carried_duplicate_error(
        self,
        conn: Connection,
        decision: Row,
        *,
        title: str | None = None,
        owner: str | None = None,
        due: str | None = None,
    ) -> str | None:
        """Refusal when a decision correction carried to its linked
        open action would make that action identical to another
        open action, the same double work the create, convert,
        edit and restore doors refuse. A closed or withdrawn
        action, and a correction that does not carry, bind
        nothing."""
        if not decision["action_id"]:
            return None
        action = conn.execute(
            "SELECT * FROM actions WHERE id=?", (decision["action_id"],)
        ).fetchone()
        if action is None or action["status"] != "open":
            return None
        new_title = str(action["title"]) if title is None else title
        new_owner = str(action["owner"]) if owner is None else owner
        new_due = str(action["due_date"]) if due is None else due
        if (
            new_title == str(action["title"])
            and new_owner == str(action["owner"])
            and new_due == str(action["due_date"])
        ):
            return None
        duplicate = self.find_duplicate_action(
            conn,
            new_title,
            new_owner,
            action["site_id"],
            new_due,
            exclude_id=action["id"],
        )
        if duplicate is None:
            return None
        return (
            f"An identical open action already exists "
            f"(action #{duplicate['id']}: same title, site, owner "
            f"and due date); correcting this decision would carry "
            f"to action #{action['id']} and count the same work "
            "twice. Nothing was saved. Deal with action "
            f"#{duplicate['id']} on its screen first, or edit "
            f"action #{action['id']} directly if it is genuinely "
            "separate work."
        )

    def _committee_correct_decision_owner(
        self, conn: Connection, m: Row, f: Fields
    ) -> Response:
        owner = f.get("owner", "").strip()
        reason = f.get("reason", "").strip()
        decision = conn.execute(
            "SELECT * FROM committee_decisions WHERE id=? AND meeting_id=?",
            (f.get("decision_id", ""), m["id"]),
        ).fetchone()
        errors = _empty_field_errors((("owner", owner), ("reason", reason)))
        if decision is None:
            errors.append("That decision is not recorded for this meeting.")
        elif owner and owner == str(decision["owner"]):
            errors.append(
                f"Owner is already recorded as '{owner}'; nothing was changed."
            )
        elif owner and _decision_clash(
            conn,
            m["id"],
            str(decision["decision"]),
            owner,
            str(decision["due_date"]),
            exclude_id=decision["id"],
        ):
            errors.append(
                "That decision, owner and due date are already "
                "recorded for this meeting; it is not counted twice."
            )
        if not errors and decision is not None and decision["action_id"]:
            linked = conn.execute(
                "SELECT owner FROM actions WHERE id=?", (decision["action_id"],)
            ).fetchone()
            if linked is not None and str(linked["owner"]) == str(decision["owner"]):
                problem = self._carried_duplicate_error(conn, decision, owner=owner)
                if problem:
                    errors.append(problem)
        if errors or decision is None:
            return self._committee_refusal(m, errors)
        conn.execute(
            "UPDATE committee_decisions SET owner=? WHERE id=?",
            (owner, decision["id"]),
        )
        if decision["action_id"]:
            # The converted action is the work that gets chased.
            # When it still stands with the decision's old owner
            # (copied at conversion, never reassigned since), the
            # correction carries to it, or the meeting names the
            # real owner while the action chases the wrong person.
            # An action deliberately assigned to someone else is
            # untouched.
            cur = conn.execute(
                "UPDATE actions SET owner=? WHERE id=? AND owner=?",
                (owner, decision["action_id"], decision["owner"]),
            )
            if cur.rowcount:
                conn.execute(
                    "INSERT INTO action_history(action_id, event_date, "
                    "event, detail) VALUES(?,?,?,?)",
                    (
                        decision["action_id"],
                        self.today_fn().isoformat(),
                        "owner corrected",
                        (
                            f"Committee decision owner corrected "
                            f"{decision['owner']} -> {owner}; {reason}"
                        ),
                    ),
                )
        store.audit(
            conn,
            "committee_meeting",
            m["id"],
            "decision_owner_corrected",
            f"decision {decision['decision']} owner "
            f"{decision['owner']} -> {owner}; {reason}",
            on=self.today_fn(),
        )
        return self.redirect(f"/committee/{m['id']}")

    def _committee_correct_decision_text(
        self, conn: Connection, m: Row, f: Fields
    ) -> Response:
        decision_text = f.get("decision", "").strip()
        reason = f.get("reason", "").strip()
        decision = conn.execute(
            "SELECT * FROM committee_decisions WHERE id=? AND meeting_id=?",
            (f.get("decision_id", ""), m["id"]),
        ).fetchone()
        errors = _empty_field_errors((("decision", decision_text), ("reason", reason)))
        if decision is None:
            errors.append("That decision is not recorded for this meeting.")
        elif decision_text and decision_text == str(decision["decision"]):
            errors.append(
                f"Decision is already recorded as '{decision_text}'; "
                "nothing was changed."
            )
        elif decision_text and _decision_clash(
            conn,
            m["id"],
            decision_text,
            str(decision["owner"]),
            str(decision["due_date"]),
            exclude_id=decision["id"],
        ):
            errors.append(
                "That decision, owner and due date are already "
                "recorded for this meeting; it is not counted twice."
            )
        if not errors and decision is not None and decision["action_id"]:
            linked = conn.execute(
                "SELECT title FROM actions WHERE id=?", (decision["action_id"],)
            ).fetchone()
            if linked is not None and str(linked["title"]) == str(decision["decision"]):
                problem = self._carried_duplicate_error(
                    conn, decision, title=decision_text
                )
                if problem:
                    errors.append(problem)
        if errors or decision is None:
            return self._committee_refusal(m, errors)
        conn.execute(
            "UPDATE committee_decisions SET decision=? WHERE id=?",
            (decision_text, decision["id"]),
        )
        if decision["action_id"]:
            # The converted action is the work that gets chased,
            # as with an owner correction. A title still standing
            # as the old decision text, and a description still
            # standing as the exact conversion text, carry the
            # correction or the meeting names the real work while
            # the action chases the wrong work. A deliberately
            # retitled or redescribed action is untouched.
            old_text = str(decision["decision"])
            old_description = (
                f"From safety committee {m['meeting_id']} "
                f"({m['meeting_date']}): {old_text}"
            )
            new_description = (
                f"From safety committee {m['meeting_id']} "
                f"({m['meeting_date']}): {decision_text}"
            )
            cur = conn.execute(
                "UPDATE actions SET "
                "title=CASE WHEN title=? THEN ? ELSE title END, "
                "description=CASE WHEN description=? THEN ? "
                "ELSE description END "
                "WHERE id=? AND (title=? OR description=?)",
                (
                    old_text,
                    decision_text,
                    old_description,
                    new_description,
                    decision["action_id"],
                    old_text,
                    old_description,
                ),
            )
            if cur.rowcount:
                conn.execute(
                    "INSERT INTO action_history(action_id, event_date, "
                    "event, detail) VALUES(?,?,?,?)",
                    (
                        decision["action_id"],
                        self.today_fn().isoformat(),
                        "decision text corrected",
                        (
                            f"Committee decision text corrected "
                            f"{old_text} -> {decision_text}; {reason}"
                        ),
                    ),
                )
        store.audit(
            conn,
            "committee_meeting",
            m["id"],
            "decision_text_corrected",
            f"decision {decision['decision']} -> {decision_text}; {reason}",
            on=self.today_fn(),
        )
        return self.redirect(f"/committee/{m['id']}")

    def _committee_correct_decision_due(
        self, conn: Connection, m: Row, f: Fields
    ) -> Response:
        due = f.get("due_date", "").strip()
        reason = f.get("reason", "").strip()
        decision = conn.execute(
            "SELECT * FROM committee_decisions WHERE id=? AND meeting_id=?",
            (f.get("decision_id", ""), m["id"]),
        ).fetchone()
        errors = _empty_field_errors((("due_date", due), ("reason", reason)))
        if decision is None:
            errors.append("That decision is not recorded for this meeting.")
        elif due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        elif due and due == str(decision["due_date"]):
            errors.append(
                f"Due date is already recorded as {due}; nothing was changed."
            )
        elif due:
            problem = _due_before_meeting_error(m, due)
            if problem:
                errors.append(problem)
            elif _decision_clash(
                conn,
                m["id"],
                str(decision["decision"]),
                str(decision["owner"]),
                due,
                exclude_id=decision["id"],
            ):
                errors.append(
                    "That decision, owner and due date are already "
                    "recorded for this meeting; it is not counted twice."
                )
        if not errors and decision is not None and decision["action_id"]:
            linked = conn.execute(
                "SELECT due_date FROM actions WHERE id=?", (decision["action_id"],)
            ).fetchone()
            if linked is not None and str(linked["due_date"]) == str(
                decision["due_date"]
            ):
                problem = self._carried_duplicate_error(conn, decision, due=due)
                if problem:
                    errors.append(problem)
        if errors or decision is None:
            return self._committee_refusal(m, errors)
        conn.execute(
            "UPDATE committee_decisions SET due_date=? WHERE id=?",
            (due, decision["id"]),
        )
        if decision["action_id"]:
            # The converted action is the work that gets chased,
            # as with an owner or text correction. When it still
            # stands with the decision's old due date (copied at
            # conversion, never moved since), the correction
            # carries to it, or the meeting names the real due
            # date while the action turns overdue on the typed
            # one. An action deliberately due another day is
            # untouched.
            cur = conn.execute(
                "UPDATE actions SET due_date=? WHERE id=? AND due_date=?",
                (due, decision["action_id"], decision["due_date"]),
            )
            if cur.rowcount:
                conn.execute(
                    "INSERT INTO action_history(action_id, event_date, "
                    "event, detail) VALUES(?,?,?,?)",
                    (
                        decision["action_id"],
                        self.today_fn().isoformat(),
                        "due date corrected",
                        (
                            f"Committee decision due date corrected "
                            f"{decision['due_date']} -> {due}; {reason}"
                        ),
                    ),
                )
        store.audit(
            conn,
            "committee_meeting",
            m["id"],
            "decision_due_corrected",
            f"decision {decision['decision']} due date "
            f"{decision['due_date']} -> {due}; {reason}",
            on=self.today_fn(),
        )
        return self.redirect(f"/committee/{m['id']}")
