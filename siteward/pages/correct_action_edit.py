"""Corrective-action edit form. Split from correct_action.py
by job; CorrectActionMixin inherits this.
"""

from typing import Any

from .. import store
from .action_form_common import ActionFormMixin
from .common import Connection, Fields, Files, Response, Row, field_changes
from .correct_records_common import identity_key


class CorrectActionEditMixin(ActionFormMixin):
    def _action_edit(
        self,
        conn: Connection,
        f: Fields,
        files: Files,
        action: Any,
        action_id: str,
    ) -> Response | None:
        if action["status"] == "withdrawn":
            # A withdrawn action is restored before it is
            # corrected, like a withdrawn report: editing it
            # in place would rewrite a record that counts
            # nowhere while its withdraw reason stands.
            row = conn.execute(
                "SELECT detail FROM audit_log WHERE entity='action' "
                "AND entity_id=? AND event='withdrawn' "
                "ORDER BY id DESC LIMIT 1",
                (str(action_id),),
            ).fetchone()
            reason = row["detail"] if row and row["detail"] else "no reason recorded"
            return self.html(
                "Action",
                self.errors_block(
                    [
                        (
                            f"Action #{action_id} is withdrawn ({reason}); "
                            "restore it before correcting it. "
                            "Nothing was changed."
                        )
                    ]
                ),
            )
        title, owner, errors = self._action_form_head(
            f, owner_required="Owner is required."
        )
        self._action_due_errors(
            f,
            errors,
            invalid_suffix="; the recorded due date was kept",
        )
        self._action_linked_due_errors(
            conn,
            f.get("due_date", ""),
            (
                ("Observation", action["observation_id"]),
                ("Injury case", action["incident_id"]),
            ),
            errors,
        )
        if action["drill_finding_id"] and self.valid_date(f.get("due_date", "")):
            # Converting a drill finding refuses a due date
            # before the drill; editing the converted action
            # must refuse the same date, or it reads overdue
            # for work that could not exist yet.
            drill = conn.execute(
                "SELECT d.drill_id, d.drill_date FROM drill_findings "
                "JOIN emergency_drills d "
                "ON d.id=drill_findings.drill_id "
                "WHERE drill_findings.id=?",
                (action["drill_finding_id"],),
            ).fetchone()
            if drill is not None and f["due_date"] < str(drill["drill_date"]):
                errors.append(
                    f"Due date {f['due_date']} is before drill "
                    f"{drill['drill_id']} was held on "
                    f"{drill['drill_date']}; a corrective action "
                    "converted from that drill cannot be due "
                    "before it happened. Nothing was saved."
                )
        if self.valid_date(f.get("due_date", "")):
            # Converting a hazard report, a committee decision
            # or an exposure sample likewise refuses a due date
            # before that source existed; editing the converted
            # action must refuse the same date for each link.
            for link, query, noun, phrase in (
                (
                    "hazard_report_id",
                    ("SELECT report_id, reported_date FROM hazard_reports WHERE id=?"),
                    "hazard report",
                    "was reported on",
                ),
                (
                    "committee_decision_id",
                    (
                        "SELECT m.meeting_id, m.meeting_date FROM "
                        "committee_decisions "
                        "JOIN committee_meetings m "
                        "ON m.id=committee_decisions.meeting_id "
                        "WHERE committee_decisions.id=?"
                    ),
                    "committee meeting",
                    "was held on",
                ),
                (
                    "exposure_sample_id",
                    ("SELECT sample_id, sampled_date FROM exposure_samples WHERE id=?"),
                    "exposure sample",
                    "was sampled on",
                ),
            ):
                if not action[link]:
                    continue
                source = conn.execute(query, (action[link],)).fetchone()
                if source is None:
                    continue
                source_id, source_date = source[0], str(source[1])
                if f["due_date"] < source_date:
                    errors.append(
                        f"Due date {f['due_date']} is before "
                        f"{noun} {source_id} {phrase} {source_date}; "
                        "a corrective action converted from it "
                        "cannot be due before it happened. "
                        "Nothing was saved."
                    )
        target = self.site_target(conn, f, errors)
        if (
            target is not None
            and target["closed_date"]
            and target["id"] != action["site_id"]
        ):
            # Moving an action onto a closed establishment
            # is new work there, refused by name like a new
            # action at it; correcting an action that
            # already sits there without moving it is not.
            errors.append(
                f"{target['name']} is closed "
                f"({target['closed_date']}); a corrective "
                "action cannot be moved onto a closed "
                "establishment — reopen the site first if "
                "that closure was wrong. Nothing was saved."
            )
        if (
            target is not None
            and f.get("due_date")
            and self.valid_date(f["due_date"])
            and (
                f["due_date"] != action["due_date"]
                or int(target["id"]) != int(action["site_id"])
            )
            and not (
                target["closed_date"] and int(target["id"]) != int(action["site_id"])
            )
        ):
            # Creating an action due before its site opened
            # (or after it closed) is refused; editing the
            # due date, or moving the action, must recheck
            # the same lifecycle, or the one-day typo
            # back-fills a period before the site existed.
            # An edit leaving due date and site unchanged
            # makes no new dated entry, so correcting an
            # action already sitting at a since-closed site
            # still works.
            problem = self.lifecycle_error(target, f["due_date"], "corrective action")
            if problem:
                errors.append(problem)
        if target is not None:
            # The linked record happened at its own site, the
            # same constraint creating the link checks: an edit
            # cannot move the action answering it onto another
            # site, where it would count and be
            # effectiveness-checked where it never happened.
            # Converted actions carry the same link: conversion
            # sets the site from the drill, hazard report,
            # committee meeting or exposure sample, so editing
            # one onto another site is refused the same way.
            for field, query, noun in (
                (
                    "observation_id",
                    ("SELECT site_id, '#' || id FROM observations WHERE id=?"),
                    "Observation",
                ),
                (
                    "incident_id",
                    "SELECT site_id, '#' || id FROM incidents WHERE id=?",
                    "Injury case",
                ),
                (
                    "drill_finding_id",
                    (
                        "SELECT d.site_id, d.drill_id FROM drill_findings "
                        "JOIN emergency_drills d "
                        "ON d.id=drill_findings.drill_id "
                        "WHERE drill_findings.id=?"
                    ),
                    "Drill",
                ),
                (
                    "hazard_report_id",
                    "SELECT site_id, report_id FROM hazard_reports WHERE id=?",
                    "Hazard report",
                ),
                (
                    "committee_decision_id",
                    (
                        "SELECT m.site_id, m.meeting_id "
                        "FROM committee_decisions "
                        "JOIN committee_meetings m "
                        "ON m.id=committee_decisions.meeting_id "
                        "WHERE committee_decisions.id=?"
                    ),
                    "Committee meeting",
                ),
                (
                    "exposure_sample_id",
                    "SELECT site_id, sample_id FROM exposure_samples WHERE id=?",
                    "Exposure sample",
                ),
            ):
                linked_id = action[field]
                if not linked_id:
                    continue
                linked = conn.execute(query, (linked_id,)).fetchone()
                if linked is None or int(linked[0]) == int(target["id"]):
                    continue
                home = conn.execute(
                    "SELECT name FROM sites WHERE id=?",
                    (linked[0],),
                ).fetchone()
                errors.append(
                    f"{noun} {linked[1]} was recorded at "
                    f"{home['name'] if home else 'another site'}, "
                    f"not {target['name']}; the action belongs "
                    "at the site of the record it answers and "
                    "cannot be edited onto another site. "
                    "Nothing was saved."
                )

        # The duplicate guard runs on edit too, excluding the
        # action itself: editing an open action onto another
        # open one (same title, site, owner and due date,
        # ignoring case, zero-width, NFC/NFD and extra spaces)
        # is the same double work creating the copy is refused
        # for. An edit leaving that identity unchanged makes no
        # new copy, so a pair already confirmed separate stays
        # editable without re-confirming.
        def action_key(value: str) -> str:
            return " ".join(identity_key(value).split())

        def identity(
            title_: str, owner_: str, site_id_: int, due_date_: str
        ) -> tuple[str, str, int, str]:
            return (action_key(title_), action_key(owner_), site_id_, due_date_)

        duplicate_action: Row | None = None
        if (
            not errors
            and action["status"] == "open"
            and identity(title, owner, int(f["site_id"]), f["due_date"])
            != identity(
                action["title"],
                action["owner"],
                action["site_id"],
                action["due_date"],
            )
        ):
            duplicate_action = self.find_duplicate_action(
                conn,
                title,
                owner,
                f["site_id"],
                f["due_date"],
                exclude_id=action_id,
            )
            self._duplicate_action_errors(f, duplicate_action, errors, verb="keep")
        if errors:
            return self.html("Action", self.errors_block(errors))
        new_values: dict[str, str | int] = {
            "title": title,
            "description": f.get("description", "").strip(),
            "site_id": int(f["site_id"]),
            "owner": owner,
            "due_date": f["due_date"],
        }
        if all(
            new_values[field] == (action[field] or "")
            or (field == "site_id" and new_values[field] == int(action[field]))
            for field in new_values
        ):
            return self.html(
                "Action",
                self.errors_block(
                    [
                        (
                            f"Action #{action_id} already stands with "
                            "these values; a correction that changes "
                            "nothing is refused and no history line "
                            "is written. Nothing was saved."
                        )
                    ]
                ),
            )
        conn.execute(
            "UPDATE actions SET title=?, description=?, site_id=?, "
            "owner=?, due_date=? WHERE id=?",
            (*new_values.values(), action_id),
        )
        detail = "; ".join(field_changes(action, new_values)) or "no field changed"
        store.log_action(
            conn, int(action_id), "edited / reassigned", detail, on=self.today_fn()
        )
        store.audit(conn, "action", action_id, "edited", detail, on=self.today_fn())
        if duplicate_action is not None:
            store.audit(
                conn,
                "action",
                action_id,
                "separate action confirmed",
                f"Edited to be identical to open action "
                f"#{duplicate_action['id']}; kept as separate "
                "because: " + f["duplicate_action_reason"].strip(),
                on=self.today_fn(),
            )
        return None
