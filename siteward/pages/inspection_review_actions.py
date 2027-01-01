"""Spawned-action decisions after inspection round rework."""

from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, PageMixin, Response, Row


class InspectionReviewActionsMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by InspectionsMixin in the combined app.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

        # Provided by CorrectRecordsMixin in the combined app.
        def _too_far_future(
            self, label: str, value: str | None, days: int | None, tail: str
        ) -> str | None: ...

    def _inspection_errors(self, errors: list[str]) -> Response:
        return self.html("Inspection", self.errors_block(errors))

    def _review_spawned_actions(
        self,
        conn: Connection,
        f: Fields,
        insp: Row,
        inspection_id: str,
        today: str,
    ) -> Response:
        previous = conn.execute(
            "SELECT * FROM inspections WHERE round_id=? AND version=?",
            (insp["round_id"], insp["version"] - 1),
        ).fetchone()
        if previous is None:
            return self._inspection_errors(
                [
                    (
                        "No previous version; no spawned actions to "
                        "decide. Nothing was saved."
                    )
                ]
            )
        actions = conn.execute(
            "SELECT a.*, o.observed_date AS linked_observed_date "
            "FROM actions a JOIN observations o "
            "ON o.id=a.observation_id WHERE o.inspection_id=?",
            (previous["id"],),
        ).fetchall()
        errors = []
        decided = {
            r["action_id"]: r
            for r in conn.execute(
                "SELECT * FROM spawned_action_decisions WHERE inspection_id=?",
                (inspection_id,),
            )
        }
        for action in actions:
            choice = f.get(f"action_choice_{action['id']}", "")
            if choice not in ("keep", "amend", "withdraw"):
                # The decision is a closed choice, read as typed:
                # an unoffered value (banana, KEEP, a VT-padded
                # keep) is refused naming the action and what was
                # typed, instead of a bare "choose" that hides
                # where the fault is. Empty stays the
                # required-choice refusal.
                if not choice:
                    errors.append(
                        f"Choose keep, amend, or withdraw for action "
                        f"'{action['title']}'."
                    )
                elif problem := self._control_char(
                    f"Decision for action '{action['title']}'", choice
                ):
                    errors.append(problem)
                else:
                    errors.append(
                        f"Decision '{choice}' for action "
                        f"'{action['title']}' is not one of the choices "
                        "offered; choose keep, amend, or withdraw. "
                        "Nothing was saved."
                    )
            if (
                choice == "withdraw"
                and not f.get(f"action_reason_{action['id']}", "").strip()
            ):
                errors.append(
                    f"A reason is required to withdraw action '{action['title']}'."
                )
            if (
                action["id"] in decided
                and not f.get(f"action_correction_reason_{action['id']}", "").strip()
            ):
                errors.append(
                    f"Action '{action['title']}' was already "
                    f"decided ({decided[action['id']]['choice']}); "
                    "changing it needs a written correction "
                    "reason naming old -> new."
                )
            if action["status"] == "closed" and choice in ("amend", "withdraw"):
                errors.append(
                    f"Action '{action['title']}' is closed with "
                    "evidence; it cannot be amended or withdrawn "
                    "by a round decision."
                )
            if choice == "amend":
                # Amending obeys the same guards as editing the
                # action itself: a cleared title, owner, or due
                # date is refused by name, never filled back in
                # from the record; the due date must be a real
                # date inside the site's life and not decades
                # ahead and not before the observation that
                # spawned it; and the amend cannot land on an
                # identical open action, which would count the
                # work twice.
                title = f.get(f"action_title_{action['id']}", "").strip()
                owner = f.get(f"action_owner_{action['id']}", "").strip()
                due = f.get(f"action_due_{action['id']}", "").strip()
                for label, value in (
                    ("title", title),
                    ("owner", owner),
                    ("due date", due),
                ):
                    if not value:
                        errors.append(
                            f"Amended {label} for action "
                            f"'{action['title']}' is empty; enter it — "
                            "it is never filled in for you. "
                            "Nothing was saved."
                        )
                if due and not self.valid_date(due):
                    errors.append(
                        f"Amended due date '{due}' for action "
                        f"'{action['title']}' is not a valid date. "
                        "Nothing was saved."
                    )
                elif due:
                    problem = self._too_far_future(
                        "Amended due date",
                        due,
                        3650,
                        "this cannot be a corrective-action due date",
                    )
                    if problem:
                        errors.append(problem)
                    if due < action["linked_observed_date"]:
                        errors.append(
                            f"Amended due date '{due}' for action "
                            f"'{action['title']}' is before the "
                            f"observation that spawned it "
                            f"({action['linked_observed_date']}); "
                            "work cannot be due before the finding "
                            "existed. Nothing was saved."
                        )
                    if due != action["due_date"]:
                        site = conn.execute(
                            "SELECT * FROM sites WHERE id=?",
                            (action["site_id"],),
                        ).fetchone()
                        problem = self.lifecycle_error(site, due, "corrective action")
                        if problem:
                            errors.append(problem)
                if (
                    title
                    and owner
                    and due
                    and self.valid_date(due)
                    and (
                        (title, owner, due)
                        != (action["title"], action["owner"], action["due_date"])
                        or action["status"] != "open"
                    )
                ):
                    duplicate = self.find_duplicate_action(
                        conn,
                        title,
                        owner,
                        action["site_id"],
                        due,
                        exclude_id=action["id"],
                    )
                    if duplicate is not None:
                        errors.append(
                            "An identical open action already exists "
                            f"(action #{duplicate['id']}: same title, "
                            "site, owner and due date); amending "
                            f"'{action['title']}' onto it would count "
                            "the work twice. Nothing was saved."
                        )
            for label, key, limit in (
                ("Action title", f"action_title_{action['id']}", 300),
                ("Action owner", f"action_owner_{action['id']}", 300),
                (
                    "Withdraw reason",
                    f"action_reason_{action['id']}",
                    10000,
                ),
                (
                    "Correction reason",
                    f"action_correction_reason_{action['id']}",
                    10000,
                ),
            ):
                raw = f.get(key, "")
                problem = self._too_long(label, raw.strip(), limit)
                if problem:
                    errors.append(problem)
                # Guard the typed value: strip hides VT/FF/NEL.
                problem = self._control_char(label, raw, limit > 300)
                if problem:
                    errors.append(problem)
        if errors:
            return self._inspection_errors(errors)
        for action in actions:
            choice = f[f"action_choice_{action['id']}"]
            correction = f.get(f"action_correction_reason_{action['id']}", "").strip()
            old_choice = (
                decided[action["id"]]["choice"] if action["id"] in decided else ""
            )
            if choice == "keep":
                if action["status"] == "withdrawn":
                    conn.execute(
                        "UPDATE actions SET status='open' WHERE id=?",
                        (action["id"],),
                    )
                store.log_action(
                    conn,
                    action["id"],
                    "kept after round rework",
                    f"round version {insp['version']}"
                    + (
                        f"; correction {old_choice} -> keep: {correction}"
                        if correction
                        else ""
                    ),
                    on=self.today_fn(),
                )
            elif choice == "amend":
                title = f.get(f"action_title_{action['id']}", "").strip()
                owner = f.get(f"action_owner_{action['id']}", "").strip()
                due = f.get(f"action_due_{action['id']}", "").strip()
                conn.execute(
                    "UPDATE actions SET title=?, owner=?, "
                    "due_date=?, status='open' WHERE id=?",
                    (title, owner, due, action["id"]),
                )
                store.log_action(
                    conn,
                    action["id"],
                    "amended after round rework",
                    f"title {action['title']} -> {title}; owner "
                    f"{action['owner']} -> {owner}; due "
                    f"{action['due_date']} -> {due}",
                    on=self.today_fn(),
                )
            else:
                reason = f[f"action_reason_{action['id']}"].strip()
                conn.execute(
                    "UPDATE actions SET status='withdrawn' WHERE id=?",
                    (action["id"],),
                )
                store.log_action(
                    conn,
                    action["id"],
                    "withdrawn after round rework",
                    reason,
                    on=self.today_fn(),
                )
            detail = f"inspection version {insp['version']}" + (
                f"; correction {old_choice} -> {choice}: {correction}"
                if correction
                else ""
            )
            conn.execute(
                "INSERT INTO spawned_action_decisions(inspection_id,"
                "action_id,choice,detail,decided_date) "
                "VALUES(?,?,?,?,?) ON CONFLICT(inspection_id,"
                "action_id) DO UPDATE SET choice=excluded.choice, "
                "detail=excluded.detail, "
                "decided_date=excluded.decided_date",
                (inspection_id, action["id"], choice, detail, today),
            )
            store.audit(
                conn,
                "action",
                action["id"],
                f"{choice} after round rework",
                detail,
                on=self.today_fn(),
            )
        return self.redirect(f"/inspections/{inspection_id}")
