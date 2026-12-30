"""Safety committee detail actions: attendees, decisions, converting
a decision to a corrective action, and withdraw/restore."""

from .committee_common import CommitteeCommonMixin, _empty_field_errors
from .common import Connection, Fields, Response, Row


class CommitteeActionsMixin(CommitteeCommonMixin):
    def _committee_attendee(self, conn: Connection, m: Row, f: Fields) -> Response:
        name = f.get("name", "").strip()
        role = f.get("role", "").strip()
        present = f.get("present", "").strip()
        errors = []
        if not name:
            errors.append("name is empty; enter the attendee's name.")
        if present not in ("present", "absent"):
            errors.append(
                "present is not chosen; choose present or absent — "
                "attendance is never assumed."
            )
        if name:
            existing = conn.execute(
                "SELECT name FROM committee_attendees WHERE meeting_id=? "
                "AND lower(name)=lower(?)",
                (m["id"], name),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"'{existing['name']}' is already recorded for this "
                    "meeting; the same attendee is not counted twice."
                )
        if errors:
            return self._committee_refusal(m, errors)
        conn.execute(
            "INSERT INTO committee_attendees(meeting_id, name, role, "
            "present) VALUES(?,?,?,?)",
            (m["id"], name, role, 1 if present == "present" else 0),
        )
        return self.redirect(f"/committee/{m['id']}")

    def _committee_decision(self, conn: Connection, m: Row, f: Fields) -> Response:
        decision = f.get("decision", "").strip()
        owner = f.get("owner", "").strip()
        due = f.get("due_date", "").strip()
        errors = _empty_field_errors(
            (("decision", decision), ("owner", owner), ("due_date", due))
        )
        if due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        if decision and owner and self.valid_date(due):
            existing = conn.execute(
                "SELECT id FROM committee_decisions WHERE meeting_id=? "
                "AND lower(decision)=lower(?) AND lower(owner)=lower(?) "
                "AND due_date=?",
                (m["id"], decision, owner, due),
            ).fetchone()
            if existing is not None:
                errors.append(
                    "That decision, owner and due date are already "
                    "recorded for this meeting; it is not counted twice."
                )
        if errors:
            return self._committee_refusal(m, errors)
        conn.execute(
            "INSERT INTO committee_decisions(meeting_id, decision, "
            "owner, due_date) VALUES(?,?,?,?)",
            (m["id"], decision, owner, due),
        )
        return self.redirect(f"/committee/{m['id']}")

    def _committee_convert(self, conn: Connection, m: Row, f: Fields) -> Response:
        title = f.get("title", "").strip()
        owner = f.get("owner", "").strip()
        due = f.get("due_date", "").strip()
        decision = conn.execute(
            "SELECT * FROM committee_decisions WHERE id=? AND meeting_id=?",
            (f.get("decision_id", ""), m["id"]),
        ).fetchone()
        errors = []
        if decision is None:
            errors.append("That decision is not recorded for this meeting.")
        elif decision["action_id"]:
            action = conn.execute(
                "SELECT title FROM actions WHERE id=?", (decision["action_id"],)
            ).fetchone()
            errors.append(
                "That decision is already converted to corrective "
                f"action '{action['title'] if action else decision['action_id']}'; "
                "converting again would count the work twice."
            )
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (("title", title), ("owner", owner), ("due_date", due))
            if not v
        ]
        if due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        if errors or decision is None:
            return self._committee_refusal(m, errors)
        cur = conn.execute(
            "INSERT INTO actions(title, description, site_id, owner, "
            "due_date, committee_decision_id, created_date) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                title,
                (
                    f"From safety committee {m['meeting_id']} "
                    f"({m['meeting_date']}): {decision['decision']}"
                ),
                m["site_id"],
                owner,
                due,
                decision["id"],
                self.today_fn().isoformat(),
            ),
        )
        conn.execute(
            "UPDATE committee_decisions SET action_id=? WHERE id=?",
            (cur.lastrowid, decision["id"]),
        )
        conn.execute(
            "INSERT INTO action_history(action_id, event_date, event, "
            "detail) VALUES(?,?,?,?)",
            (
                cur.lastrowid,
                self.today_fn().isoformat(),
                "created",
                f"Converted from committee decision in {m['meeting_id']}.",
            ),
        )
        return self.redirect(f"/committee/{m['id']}")

    def _committee_withdraw(
        self, conn: Connection, m: Row, f: Fields, form: str
    ) -> Response:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = _empty_field_errors(
            (("reason", reason), ("actor", actor), ("event_date", event_date))
        )
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
            future = self.future_event_date_error(event_date)
            if future:
                errors.append(future)
        if form == "withdraw" and m["withdrawn"]:
            errors.append(f"Meeting {m['meeting_id']} is already withdrawn.")
        if form == "restore" and not m["withdrawn"]:
            errors.append(f"Meeting {m['meeting_id']} is not withdrawn.")
        if errors:
            return self._committee_refusal(m, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE committee_meetings SET withdrawn=1, "
                "withdraw_reason=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", m["id"]),
            )
        else:
            conn.execute(
                "UPDATE committee_meetings SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (m["id"],),
            )
        return self.redirect(f"/committee/{m['id']}")
