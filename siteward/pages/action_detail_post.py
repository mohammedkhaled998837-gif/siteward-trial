"""Corrective action POST handlers, split from
action_detail.py by job; ActionDetailMixin inherits this,
so the combined class is unchanged.  Each handler returns
(response, error): a response to send at once, or the error
block to render above the detail page.
"""

from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, Files, PageMixin, Response, Row


class ActionDetailPostMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by InspectionsMixin in the combined app.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def _action_close(
        self,
        conn: Connection,
        f: Fields,
        files: Files,
        action: Row,
        action_id: str,
    ) -> tuple[Response | None, str]:
        error = ""
        note = f.get("evidence_note", "").strip()
        verified = f.get("verified_by", "").strip()
        errors = []
        evidence = files.get("evidence")
        if evidence is not None and not evidence[2]:
            errors.append(
                f"Evidence file '{evidence[0]}' is empty "
                "(0 bytes), so it proves nothing. Attach the "
                "original photo/document or remove the empty "
                "file; nothing was saved."
            )
        elif not note and evidence is None:
            errors.append(
                "Evidence is required: attach a photo/document "
                "or describe the evidence."
            )
        if not verified:
            errors.append("Who verified the fix is required.")
        for label, value, limit in (
            ("Closing note / evidence description", note, 10000),
            ("Verified by", verified, 300),
        ):
            problem = self._too_long(label, value, limit)
            if problem:
                errors.append(problem)
        for label, value, long_text in (
            # Raw values: strip removes whitespace control
            # characters (VT/FF/NEL), hiding them from the guard.
            (
                "Closing note / evidence description",
                f.get("evidence_note", ""),
                True,
            ),
            ("Verified by", f.get("verified_by", ""), False),
        ):
            problem = self._control_char(label, value, long_text)
            if problem:
                errors.append(problem)
        if action["status"] == "closed":
            errors.append(
                f"This action is already closed "
                f"({action['closed_date']}, verified by "
                f"{action['verified_by']}); the recorded evidence "
                "was not overwritten. Reopen it with a reason "
                "first if the fix was rejected."
            )
        elif action["status"] != "open":
            errors.append(
                f"This action is {action['status']}, not open, so it cannot be closed."
            )
        if action["status"] == "open":
            # The closure is dated today and is work verified
            # at the site: closing it after the site closed
            # would strand a closure outside the site's life,
            # as closing a safety finding then already is.
            problem = self.lifecycle_error(
                conn.execute(
                    "SELECT * FROM sites WHERE id=?", (action["site_id"],)
                ).fetchone(),
                self.today_fn().isoformat(),
                "corrective action closure",
            )
            if problem:
                errors.append(problem)
        if errors:
            error = self.errors_block(errors)
        else:
            cur = conn.execute(
                "UPDATE actions SET status='closed', closed_date=?, "
                "evidence_note=?, verified_by=? WHERE id=? "
                "AND status='open'",
                (self.today_fn().isoformat(), note, verified, action_id),
            )
            if cur.rowcount != 1:
                return self.html(
                    "Action",
                    self.errors_block(
                        [
                            (
                                "This action was already closed by "
                                "another submission; the recorded "
                                "evidence was not overwritten."
                            )
                        ]
                    ),
                ), ""
            if "evidence" in files:
                filename, ctype, data = files["evidence"]
                conn.execute(
                    "INSERT INTO photos(action_id,kind,filename,"
                    "content_type,data) VALUES(?,?,?,?,?)",
                    (action_id, "evidence", filename, ctype, data),
                )
            store.log_action(
                conn,
                int(action_id),
                "closed",
                f"Verified by {verified}. {note}",
                on=self.today_fn(),
            )
            store.audit(
                conn,
                "action",
                action_id,
                "closed",
                f"Verified by {verified}. {note}",
                on=self.today_fn(),
            )
            return self.redirect(f"/actions/{action_id}"), ""
        return None, error

    def _action_reopen(
        self,
        conn: Connection,
        f: Fields,
        files: Files,
        action: Row,
        action_id: str,
    ) -> tuple[Response | None, str]:
        error = ""
        reason = f.get("reason", "").strip()
        errors = []
        if not reason:
            errors.append("Reason for reopening is required.")
        problem = self._too_long("Reason for reopening", reason, 10000)
        if problem:
            errors.append(problem)
        problem = self._control_char("Reason for reopening", f.get("reason", ""), True)
        if problem:
            errors.append(problem)
        if action["status"] != "closed":
            errors.append(
                f"Only a closed action can be reopened; this "
                f"action is {action['status']}, so nothing was "
                "changed and no reopening was recorded."
            )
        if action["status"] == "closed":
            # Reopening puts the action back open at its site
            # today, and closing it again is dated today only:
            # reopening after the site closed would leave it
            # open at a closed site with no day it could ever
            # be closed on, as closing it then already is
            # refused. Reopening on the closure day stands.
            problem = self.lifecycle_error(
                conn.execute(
                    "SELECT * FROM sites WHERE id=?", (action["site_id"],)
                ).fetchone(),
                self.today_fn().isoformat(),
                "corrective action reopening",
            )
            if problem:
                errors.append(problem)
        if errors:
            error = self.errors_block(errors)
        else:
            cur = conn.execute(
                "UPDATE actions SET status='open', closed_date='', "
                "verified_by='', evidence_note='' "
                "WHERE id=? AND status='closed'",
                (action_id,),
            )
            if cur.rowcount != 1:
                error = self.errors_block(
                    [
                        (
                            "Only a closed action can be reopened; this "
                            "action was already changed by another "
                            "submission, so nothing was changed."
                        )
                    ]
                )
            else:
                store.log_action(
                    conn, int(action_id), "reopened", reason, on=self.today_fn()
                )
                store.audit(
                    conn,
                    "action",
                    action_id,
                    "reopened",
                    reason,
                    on=self.today_fn(),
                )
                return self.redirect(f"/actions/{action_id}"), ""
        return None, error

    def _action_correct_verified_by(
        self,
        conn: Connection,
        f: Fields,
        files: Files,
        action: Row,
        action_id: str,
    ) -> tuple[Response | None, str]:
        error = ""
        verified = f.get("verified_by", "").strip()
        reason = f.get("reason", "").strip()
        errors = []
        if not verified:
            errors.append("verified_by is empty; nothing was saved.")
        elif verified == action["verified_by"]:
            errors.append(f"verified_by is already {verified}; nothing was saved.")
        problem = self._control_char("Verified by", f.get("verified_by", ""))
        if problem:
            errors.append(problem)
        if not reason:
            errors.append("reason is empty; nothing was saved.")
        if action["status"] != "closed":
            errors.append(
                f"This action is {action['status']}, not closed, so "
                "there is no verifier to correct; nothing was saved."
            )
        if errors:
            error = self.errors_block(errors)
        else:
            note = f"verified_by {action['verified_by']} -> {verified}: {reason}"
            conn.execute(
                "UPDATE actions SET verified_by=? WHERE id=? AND status='closed'",
                (verified, action_id),
            )
            store.log_action(
                conn,
                int(action_id),
                "verifier corrected",
                note,
                on=self.today_fn(),
            )
            store.audit(
                conn,
                "action",
                action_id,
                "verifier corrected",
                note,
                on=self.today_fn(),
            )
            return self.redirect(f"/actions/{action_id}"), ""
        return None, error

    def _action_correct_evidence_note(
        self,
        conn: Connection,
        f: Fields,
        files: Files,
        action: Row,
        action_id: str,
    ) -> tuple[Response | None, str]:
        error = ""
        # A mistyped evidence note is corrected in place, like
        # the verifier name: reopening to fix the wording
        # would clear the closed date, verifier and evidence
        # and re-date a standing closure to today.
        note = f.get("evidence_note", "").strip()
        reason = f.get("reason", "").strip()
        errors = []
        if not note:
            errors.append("evidence_note is empty; nothing was saved.")
        elif note == action["evidence_note"]:
            errors.append(f"evidence_note already stands as {note}; nothing was saved.")
        problem = self._too_long("Closing note / evidence description", note, 10000)
        if problem:
            errors.append(problem)
        problem = self._control_char(
            "Closing note / evidence description",
            f.get("evidence_note", ""),
            True,
        )
        if problem:
            errors.append(problem)
        if not reason:
            errors.append("reason is empty; nothing was saved.")
        if action["status"] != "closed":
            errors.append(
                f"This action is {action['status']}, not closed, so "
                "there is no evidence note to correct; nothing was saved."
            )
        if errors:
            error = self.errors_block(errors)
        else:
            detail = f"evidence_note {action['evidence_note']} -> {note}: {reason}"
            conn.execute(
                "UPDATE actions SET evidence_note=? WHERE id=? AND status='closed'",
                (note, action_id),
            )
            store.log_action(
                conn,
                int(action_id),
                "evidence note corrected",
                detail,
                on=self.today_fn(),
            )
            store.audit(
                conn,
                "action",
                action_id,
                "evidence note corrected",
                detail,
                on=self.today_fn(),
            )
            return self.redirect(f"/actions/{action_id}"), ""
        return None, error
