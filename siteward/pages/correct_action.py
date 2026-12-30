"""Corrective-action correction page."""

from .. import store
from .action_form_common import ActionFormMixin
from .common import Connection, Fields, Files, Response, Row, esc, field_changes
from .correct_records_common import identity_key


class CorrectActionMixin(ActionFormMixin):
    def action_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        action_id: str,
        verb: str,
    ) -> Response:
        action = conn.execute(
            "SELECT * FROM actions WHERE id=?", (action_id,)
        ).fetchone()
        if action is None:
            return self.html(
                "Not found",
                f"<h1>Action #{esc(action_id)} not found</h1><p>Nothing changed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/actions")
        if verb == "edit":
            title, owner, errors = self._action_form_head(
                f, owner_required="Owner is required."
            )
            self._action_due_errors(
                f,
                errors,
                invalid_suffix="; the recorded due date was kept",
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
            if target is not None:
                # The linked record happened at its own site, the
                # same constraint creating the link checks: an edit
                # cannot move the action answering it onto another
                # site, where it would count and be
                # effectiveness-checked where it never happened.
                for field, table, noun in (
                    ("observation_id", "observations", "Observation"),
                    ("incident_id", "incidents", "Injury case"),
                ):
                    linked_id = action[field]
                    if not linked_id:
                        continue
                    linked = conn.execute(
                        f"SELECT site_id FROM {table} WHERE id=?",
                        (linked_id,),
                    ).fetchone()
                    if linked is None or int(linked["site_id"]) == int(target["id"]):
                        continue
                    home = conn.execute(
                        "SELECT name FROM sites WHERE id=?",
                        (linked["site_id"],),
                    ).fetchone()
                    errors.append(
                        f"{noun} #{linked_id} was recorded at "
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
            conn.execute(
                "UPDATE actions SET title=?, description=?, site_id=?, "
                "owner=?, due_date=? WHERE id=?",
                (*new_values.values(), action_id),
            )
            detail = "; ".join(field_changes(action, new_values)) or "no field changed"
            store.log_action(conn, int(action_id), "edited / reassigned", detail)
            store.audit(conn, "action", action_id, "edited", detail)
            if duplicate_action is not None:
                store.audit(
                    conn,
                    "action",
                    action_id,
                    "separate action confirmed",
                    f"Edited to be identical to open action "
                    f"#{duplicate_action['id']}; kept as separate "
                    "because: " + f["duplicate_action_reason"].strip(),
                )
        elif verb == "withdraw":
            reason = f.get("reason", "").strip()
            errors = []
            if not reason:
                errors.append(
                    "A reason is required to withdraw this action; "
                    "it was not withdrawn."
                )
            problem = self._too_long("Withdraw reason", reason, 10000)
            if problem:
                errors.append(problem)
            problem = self._control_char("Withdraw reason", f.get("reason", ""), True)
            if problem:
                errors.append(problem)
            if action["status"] == "withdrawn":
                errors.append("This action is already withdrawn; nothing was changed.")
            if errors:
                return self.html("Action", self.errors_block(errors))
            cur = conn.execute(
                "UPDATE actions SET status='withdrawn' WHERE id=? "
                "AND status!='withdrawn'",
                (action_id,),
            )
            if cur.rowcount != 1:
                return self.html(
                    "Action",
                    self.errors_block(
                        ["This action is already withdrawn; nothing was changed."]
                    ),
                )
            store.log_action(conn, int(action_id), "withdrawn", reason)
            store.audit(conn, "action", action_id, "withdrawn", reason)
        else:  # restore: return to the state it was withdrawn from.
            if action["status"] != "withdrawn":
                return self.html(
                    "Action",
                    self.errors_block(
                        [
                            (
                                f"This action is {action['status']}, not "
                                "withdrawn, so there is nothing to restore; "
                                "nothing was changed."
                            )
                        ]
                    ),
                )
            # A closed action keeps its closed_date/evidence while
            # withdrawn (reopening is what clears closed_date), so
            # that record names the prior state: closed stays
            # closed, never back open/overdue.
            prior = "closed" if action["closed_date"] else "open"
            cur = conn.execute(
                "UPDATE actions SET status=? WHERE id=? AND status='withdrawn'",
                (prior, action_id),
            )
            if cur.rowcount != 1:
                return self.html(
                    "Action",
                    self.errors_block(
                        [
                            (
                                "This action was already restored by another "
                                "submission; nothing was changed."
                            )
                        ]
                    ),
                )
            store.log_action(conn, int(action_id), "restored", f"restored to {prior}")
            store.audit(conn, "action", action_id, "restored", f"restored to {prior}")
        return self.redirect(f"/actions/{action_id}")
