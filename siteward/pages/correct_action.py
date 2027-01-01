"""Corrective-action correction page."""

from .. import store
from .common import Connection, Fields, Files, Response, Row, esc
from .correct_action_edit import CorrectActionEditMixin


class CorrectActionMixin(CorrectActionEditMixin):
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
            edited = self._action_edit(conn, f, files, action, action_id)
            if edited is not None:
                return edited
        elif verb == "withdraw":
            reason = f.get("reason", "").strip()
            errors = []
            if not reason:
                errors.append(
                    "A reason is required to withdraw this action; "
                    "it was not withdrawn."
                )
            withdraw_problem = self._too_long("Withdraw reason", reason, 10000)
            if withdraw_problem:
                errors.append(withdraw_problem)
            withdraw_problem = self._control_char(
                "Withdraw reason", f.get("reason", ""), True
            )
            if withdraw_problem:
                errors.append(withdraw_problem)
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
            store.log_action(
                conn, int(action_id), "withdrawn", reason, on=self.today_fn()
            )
            store.audit(
                conn, "action", action_id, "withdrawn", reason, on=self.today_fn()
            )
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
            if action["hazard_report_id"]:
                report = conn.execute(
                    "SELECT report_id, withdrawn FROM hazard_reports WHERE id=?",
                    (action["hazard_report_id"],),
                ).fetchone()
                if report is not None and report["withdrawn"]:
                    # Live work must not stand on a withdrawn
                    # source, the same rule as creating an action
                    # for a withdrawn record: the report is
                    # restored first, then its action.
                    return self.html(
                        "Action",
                        self.errors_block(
                            [
                                (
                                    f"Report {report['report_id']} is "
                                    "withdrawn; a live corrective action "
                                    "cannot answer a withdrawn report — "
                                    "restore the report first. Nothing "
                                    "was changed."
                                )
                            ]
                        ),
                    )
            prior = "closed" if action["closed_date"] else "open"
            # Restoring brings the action back live at its site, so
            # the same site-life rule as recording it applies: an
            # open action due after the site closed, or a closed
            # action whose closure is dated after it (withdrawn
            # before closure, so closure was not blocked), stays
            # withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (action["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site,
                str(action["closed_date"] or action["due_date"]),
                "corrective action closure"
                if prior == "closed"
                else "corrective action",
            )
            if problem:
                return self.html("Action", self.errors_block([problem]))
            restore_duplicate: Row | None = None
            if prior == "open":
                # The same work may have been recorded again while
                # this action was withdrawn; restoring it beside
                # that identical open action double-counts one
                # job, so the create/edit guard runs here too:
                # refused naming the standing action unless the
                # manager ticks separate work and writes why.
                restore_errors: list[str] = []
                confirm = f.get("confirm_duplicate_action", "")
                if confirm not in ("", "1"):
                    restore_errors.append(
                        "The separate-work confirmation box was sent "
                        f"as '{confirm}'; only a ticked box confirms "
                        "the action is genuinely separate work. "
                        "Nothing was saved."
                    )
                restore_duplicate = self.find_duplicate_action(
                    conn,
                    action["title"],
                    action["owner"],
                    action["site_id"],
                    action["due_date"],
                    exclude_id=action_id,
                )
                self._duplicate_action_errors(
                    f, restore_duplicate, restore_errors, verb="restore"
                )
                if restore_errors:
                    return self.html("Action", self.errors_block(restore_errors))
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
            store.log_action(
                conn,
                int(action_id),
                "restored",
                f"restored to {prior}",
                on=self.today_fn(),
            )
            store.audit(
                conn,
                "action",
                action_id,
                "restored",
                f"restored to {prior}",
                on=self.today_fn(),
            )
            if restore_duplicate is not None:
                store.audit(
                    conn,
                    "action",
                    action_id,
                    "separate action confirmed",
                    f"Restored identical to open action "
                    f"#{restore_duplicate['id']}; kept as separate "
                    "because: " + f["duplicate_action_reason"].strip(),
                    on=self.today_fn(),
                )
        return self.redirect(f"/actions/{action_id}")
