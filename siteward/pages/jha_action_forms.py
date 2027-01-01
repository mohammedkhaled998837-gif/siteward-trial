"""Job hazard analysis actions: steps, review, sign-off, revision,
withdraw/restore, and CSV export.  See pages/jha.py for sources."""

from ..importing_common import identity_key
from .common import Connection, Fields, PageMixin, Response, Row

CONTROL_KINDS = (
    "elimination",
    "substitution",
    "engineering",
    "administrative",
    "ppe",
)


class JhaActionFormsMixin(PageMixin):
    def _jha_refusal(self, j: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _jha_history(
        self,
        conn: Connection,
        jha_pk: int,
        revision: int,
        event: str,
        actor: str,
        event_date: str,
        detail: str,
    ) -> None:
        raise NotImplementedError

    def _jha_moment_lifecycle_error(
        self, conn: Connection, j: Row, on_date: str, what: str
    ) -> str:
        raise NotImplementedError

    def _jha_revision_floor_error(
        self, conn: Connection, j: Row, field: str, value: str
    ) -> str:
        raise NotImplementedError

    def _jha_correction_date_errors(
        self,
        event_date: str,
        floor_date: str,
        floor_label: str,
        act: str = "a correction",
        undoes: str = "what it corrects",
    ) -> list[str]:
        raise NotImplementedError

    @staticmethod
    def _identical_live_jha_error(
        conn: Connection,
        j: Row,
        prepared_by: str | None = None,
        location: str | None = None,
    ) -> str | None:
        raise NotImplementedError

    def _jha_action_add_step(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        if j["status"] not in ("draft", "reviewed"):
            return self._jha_refusal(
                j,
                [
                    (
                        f"{j['jha_id']} is {j['status']}; a signed "
                        "analysis is not edited — revise it with a "
                        "reason first, so the signed revision stays "
                        "in the history."
                    )
                ],
            )
        values = {
            k: get(k)
            for k in ("step", "hazard", "control_kind", "controls", "responsible")
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("step", "hazard", "control_kind", "controls")
            if not values[k]
        ]
        if values["control_kind"] and values["control_kind"] not in CONTROL_KINDS:
            errors.append(
                f"control_kind '{values['control_kind']}' is not one of "
                + ", ".join(CONTROL_KINDS)
                + " (the hierarchy of controls)."
            )
        if not errors:
            # The same step resubmitted (respelled or not) is
            # one step, never counted twice; refusing it also
            # keeps a reviewed analysis reviewed.
            for other in conn.execute(
                "SELECT * FROM jha_steps WHERE jha_id=? ORDER BY step_no",
                (j["id"],),
            ):
                if all(
                    identity_key(str(other[k] or "")) == identity_key(values[k])
                    for k in values
                ):
                    errors.append(
                        f"This step is already recorded as step "
                        f"{other['step_no']} ('{other['step']}') "
                        "with the same hazard, control and "
                        "responsible person; the same step is "
                        "never recorded twice. Nothing was saved."
                    )
                    break
        if errors:
            return self._jha_refusal(j, errors)
        step_no = conn.execute(
            "SELECT COALESCE(MAX(step_no),0)+1 FROM jha_steps WHERE jha_id=?",
            (j["id"],),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO jha_steps(jha_id, step_no, step, hazard, "
            "control_kind, controls, responsible) VALUES(?,?,?,?,?,?,?)",
            (
                j["id"],
                step_no,
                values["step"],
                values["hazard"],
                values["control_kind"],
                values["controls"],
                values["responsible"],
            ),
        )
        # A step added after review changes what was reviewed.
        if j["status"] == "reviewed":
            conn.execute(
                "UPDATE job_hazard_analyses SET status='draft', "
                "reviewer='', review_date='', review_notes='' WHERE id=?",
                (j["id"],),
            )
        self._jha_history(
            conn,
            j["id"],
            j["revision"],
            "step added",
            j["prepared_by"],
            self.today_fn().isoformat(),
            f"Step {step_no}: {values['step']} — hazard: "
            f"{values['hazard']}; {values['control_kind']} control: "
            f"{values['controls']}.",
        )
        return self.redirect(f"/jha/{j['id']}")

    def _jha_action_review(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        errors = []
        steps = conn.execute(
            "SELECT COUNT(*) FROM jha_steps WHERE jha_id=?", (j["id"],)
        ).fetchone()[0]
        if j["status"] not in ("draft", "reviewed"):
            errors.append(
                f"{j['jha_id']} is {j['status']}; only a draft can be reviewed."
            )
        if steps == 0:
            errors.append(
                "This analysis has no job step yet; add at least one "
                "step with its hazard and control before review."
            )
        for k in ("reviewer", "review_date"):
            if not get(k):
                errors.append(f"{k} is empty; enter it.")
        if get("review_date") and not self.valid_date(get("review_date")):
            errors.append(f"review_date '{get('review_date')}' is not a valid date.")
        elif get("review_date") and get("review_date") < j["prepared_date"]:
            errors.append(
                f"review_date {get('review_date')} is before "
                f"prepared_date {j['prepared_date']}."
            )
        future = self.future_event_date_error(get("review_date"), "review_date")
        if future:
            errors.append(future)
        floor = self._jha_revision_floor_error(
            conn, j, "review_date", get("review_date")
        )
        if floor:
            errors.append(floor)
        problem = self._jha_moment_lifecycle_error(
            conn, j, get("review_date"), "JHA review"
        )
        if problem:
            errors.append(problem)
        if (
            j["status"] == "reviewed"
            and get("reviewer") == str(j["reviewer"])
            and get("review_date") == str(j["review_date"])
            and get("review_notes") == str(j["review_notes"])
        ):
            errors.append(
                f"{j['jha_id']} already stands reviewed by "
                f"{j['reviewer']} on {j['review_date']} with these "
                "notes; resubmitting the same review records "
                "nothing twice. Nothing was saved."
            )
        if errors:
            return self._jha_refusal(j, errors)
        conn.execute(
            "UPDATE job_hazard_analyses SET status='reviewed', "
            "reviewer=?, review_date=?, review_notes=? WHERE id=?",
            (get("reviewer"), get("review_date"), get("review_notes"), j["id"]),
        )
        self._jha_history(
            conn,
            j["id"],
            j["revision"],
            "reviewed",
            get("reviewer"),
            get("review_date"),
            get("review_notes") or "Reviewed.",
        )
        return self.redirect(f"/jha/{j['id']}")

    def _jha_action_sign(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        errors = []
        if j["status"] != "reviewed":
            errors.append(
                f"{j['jha_id']} is {j['status']}; it must be reviewed "
                "by a named reviewer before sign-off."
            )
        for k in ("signer", "sign_date"):
            if not get(k):
                errors.append(f"{k} is empty; enter it.")
        if get("sign_date") and not self.valid_date(get("sign_date")):
            errors.append(f"sign_date '{get('sign_date')}' is not a valid date.")
        elif (
            get("sign_date")
            and j["review_date"]
            and get("sign_date") < j["review_date"]
        ):
            errors.append(
                f"sign_date {get('sign_date')} is before "
                f"review_date {j['review_date']}."
            )
        future = self.future_event_date_error(get("sign_date"), "sign_date")
        if future:
            errors.append(future)
        floor = self._jha_revision_floor_error(conn, j, "sign_date", get("sign_date"))
        if floor:
            errors.append(floor)
        problem = self._jha_moment_lifecycle_error(
            conn, j, get("sign_date"), "JHA sign-off"
        )
        if problem:
            errors.append(problem)
        if errors:
            return self._jha_refusal(j, errors)
        conn.execute(
            "UPDATE job_hazard_analyses SET status='signed', signer=?, "
            "sign_date=? WHERE id=?",
            (get("signer"), get("sign_date"), j["id"]),
        )
        self._jha_history(
            conn,
            j["id"],
            j["revision"],
            "signed",
            get("signer"),
            get("sign_date"),
            f"Signed off for {j['site_name']} by {get('signer')} "
            f"on {get('sign_date')}.",
        )
        return self.redirect(f"/jha/{j['id']}")

    def _jha_action_correct_person(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        field, label, noun = (
            ("prepared_by", "Prepared by", "preparer")
            if form == "correct_prepared_by"
            else ("signer", "Signer", "signer")
        )
        errors = []
        if j["status"] == "withdrawn":
            errors.append(
                f"{j['jha_id']} is withdrawn; restore it before "
                f"correcting the {noun} name."
            )
        elif field == "signer" and not j["signer"]:
            errors.append(
                f"{j['jha_id']} is {j['status']} and has no signer "
                "yet; nothing was changed."
            )
        if not get(field):
            errors.append(f"{field} is empty; enter it.")
        elif get(field) == j[field]:
            errors.append(f"{field} is already '{j[field]}'; nothing was changed.")
        if not get("reason"):
            errors.append("reason is empty; enter it.")
        if field == "prepared_by" and get(field) and j["status"] != "withdrawn":
            # Correcting the preparer onto a standing identical
            # analysis would count one analysis twice, the
            # state recording a new analysis refuses.
            clash = self._identical_live_jha_error(conn, j, prepared_by=get(field))
            if clash:
                errors.append(clash)
        if errors:
            return self._jha_refusal(j, errors)
        conn.execute(
            f"UPDATE job_hazard_analyses SET {field}=? WHERE id=?",
            (get(field), j["id"]),
        )
        self._jha_history(
            conn,
            j["id"],
            j["revision"],
            f"{field.replace('_', '-')} corrected",
            get(field),
            self.today_fn().isoformat(),
            f"{label} corrected from '{j[field]}' to "
            f"'{get(field)}': {get('reason')}. Status, "
            "revision, review, sign-off and review-due date stand.",
        )
        return self.redirect(f"/jha/{j['id']}")

    def _jha_action_revise(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        errors = []
        if j["status"] != "signed":
            errors.append(
                f"{j['jha_id']} is {j['status']}; only a signed "
                "analysis is revised — a draft is edited directly."
            )
        for k in ("reason", "revised_by", "revised_date", "review_due_date"):
            if not get(k):
                errors.append(f"{k} is empty; enter it.")
        for k in ("revised_date", "review_due_date"):
            if get(k) and not self.valid_date(get(k)):
                errors.append(f"{k} '{get(k)}' is not a valid date.")
        future = self.future_event_date_error(get("revised_date"), "revised_date")
        if future:
            errors.append(future)
        if (
            self.valid_date(get("revised_date"))
            and j["sign_date"]
            and get("revised_date") < j["sign_date"]
        ):
            errors.append(
                f"revised_date {get('revised_date')} is before "
                f"sign_date {j['sign_date']}; a signed analysis "
                "cannot be revised before it was signed."
            )
        problem = self._jha_moment_lifecycle_error(
            conn, j, get("revised_date"), "JHA revision"
        )
        if problem:
            errors.append(problem)
        if (
            self.valid_date(get("revised_date"))
            and self.valid_date(get("review_due_date"))
            and get("review_due_date") < get("revised_date")
        ):
            errors.append(
                f"review_due_date {get('review_due_date')} is "
                f"before revised_date {get('revised_date')}."
            )
        if errors:
            return self._jha_refusal(j, errors)
        steps = conn.execute(
            "SELECT * FROM jha_steps WHERE jha_id=? ORDER BY step_no",
            (j["id"],),
        ).fetchall()
        snapshot = (
            f"Revision {j['revision']} as signed: reviewed by "
            f"{j['reviewer']} on {j['review_date']}, signed by "
            f"{j['signer']} on {j['sign_date']}, review due "
            f"{j['review_due_date']}. Steps: "
            + "; ".join(
                f"{s['step_no']}. {s['step']} — hazard: {s['hazard']}; "
                f"{s['control_kind']} control: {s['controls']}"
                for s in steps
            )
        )
        conn.execute(
            "UPDATE job_hazard_analyses SET status='draft', "
            "revision=revision+1, reviewer='', review_date='', "
            "review_notes='', signer='', sign_date='', "
            "review_due_date=? WHERE id=?",
            (get("review_due_date"), j["id"]),
        )
        self._jha_history(
            conn,
            j["id"],
            j["revision"],
            "revised",
            get("revised_by"),
            get("revised_date"),
            f"Reason: {get('reason')}. {snapshot}",
        )
        return self.redirect(f"/jha/{j['id']}")

    def _jha_action_correct_reviewer(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        errors = []
        if not j["reviewer"]:
            errors.append(
                f"{j['jha_id']} has no reviewer recorded yet; record the review first."
            )
        if j["status"] == "withdrawn":
            errors.append(
                f"{j['jha_id']} is withdrawn; restore it before "
                "correcting the reviewer name."
            )
        for k in ("reviewer", "reason", "actor", "event_date"):
            if not get(k):
                errors.append(f"{k} is empty; enter it.")
        if get("reviewer") and get("reviewer") == j["reviewer"]:
            errors.append(
                f"reviewer '{get('reviewer')}' is already the "
                "recorded reviewer; nothing was changed."
            )
        errors.extend(
            self._jha_correction_date_errors(
                get("event_date"), str(j["review_date"] or ""), "review_date"
            )
        )
        if errors:
            return self._jha_refusal(j, errors)
        conn.execute(
            "UPDATE job_hazard_analyses SET reviewer=? WHERE id=?",
            (get("reviewer"), j["id"]),
        )
        self._jha_history(
            conn,
            j["id"],
            j["revision"],
            "reviewer corrected",
            get("actor"),
            get("event_date"),
            f"Reviewer {j['reviewer']} -> {get('reviewer')}. "
            f"Reason: {get('reason')}. Status, revision, review "
            "date and sign-off unchanged.",
        )
        return self.redirect(f"/jha/{j['id']}")
