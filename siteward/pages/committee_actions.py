"""Safety committee detail actions: attendees, decisions, converting
a decision to a corrective action, and withdraw/restore."""

from .. import store
from ..importing_common import identity_key
from .committee_common import (
    _empty_field_errors,
    _identical_live_meeting,
    _identical_meeting_error,
)
from .committee_correct import (
    CommitteeCorrectMixin,
    _decision_clash,
    _due_before_meeting_error,
)
from .common import Connection, Fields, Response, Row

__all__ = ["CommitteeActionsMixin", "_decision_clash", "_due_before_meeting_error"]


class CommitteeActionsMixin(CommitteeCorrectMixin):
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
            existing = next(
                (
                    row
                    for row in conn.execute(
                        "SELECT name FROM committee_attendees WHERE meeting_id=?",
                        (m["id"],),
                    ).fetchall()
                    if identity_key(str(row["name"])) == identity_key(name)
                ),
                None,
            )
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
        elif due:
            problem = _due_before_meeting_error(m, due)
            if problem:
                errors.append(problem)
        if (
            decision
            and owner
            and self.valid_date(due)
            and _decision_clash(conn, m["id"], decision, owner, due)
        ):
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
        elif due:
            problem = _due_before_meeting_error(m, due)
            if problem:
                errors.append(problem)
            # Same site-life rule as creating the action by hand
            # or converting a hazard report: an action due after
            # the site closed would stand open at a closed site,
            # never faced at closure. Due on the closure day
            # itself stands.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (m["site_id"],)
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
                conn, title, owner, m["site_id"], due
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
                        "A reason is required to convert a decision "
                        "into a second identical action: write why it "
                        "is separate work."
                    )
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
        if form == "withdraw" and not m["withdrawn"]:
            # A decision converted to a corrective action keeps the
            # meeting live: withdrawing it would leave the open
            # action with a withdrawn source, like a hazard report.
            converted = conn.execute(
                "SELECT d.decision, d.action_id FROM committee_decisions d "
                "JOIN actions a ON a.id=d.action_id "
                "WHERE d.meeting_id=? AND a.status<>'withdrawn' "
                "ORDER BY d.id LIMIT 1",
                (m["id"],),
            ).fetchone()
            if converted is not None:
                errors.append(
                    f"Meeting {m['meeting_id']} has decision "
                    f'"{converted["decision"]}" converted to action '
                    f"#{converted['action_id']}; withdraw that action "
                    "on its screen instead, so the meeting and the "
                    "work stay linked."
                )
        if form == "restore" and not m["withdrawn"]:
            errors.append(f"Meeting {m['meeting_id']} is not withdrawn.")
        elif form == "restore":
            # An identical meeting re-recorded while this one was
            # withdrawn already stands live; restoring this one too
            # would count the same meeting twice.
            other = _identical_live_meeting(
                conn,
                m["site_id"],
                str(m["meeting_date"]),
                str(m["chair"]),
                int(m["cadence_days"]),
                str(m["notes"] or ""),
                exclude_id=m["id"],
            )
            if other is not None:
                errors.append(_identical_meeting_error(other))
            # Restoring brings the meeting back live at its site, so
            # the same site-life rule as recording it applies: a
            # meeting dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (m["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(m["meeting_date"]), "meeting")
            if problem:
                errors.append(problem)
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
        # The cycle stays in history: restoring clears the standing
        # reason, never the record that it was withdrawn and why.
        store.audit(
            conn,
            "committee_meeting",
            m["id"],
            "withdrawn" if form == "withdraw" else "restored",
            f"{form}: {reason} ({actor}, {event_date})",
            on=self.today_fn(),
        )
        return self.redirect(f"/committee/{m['id']}")
