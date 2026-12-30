"""Job hazard analysis actions: steps, review, sign-off, revision,
withdraw/restore, and CSV export.  See pages/jha.py for sources."""

import csv
import io

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell as _csv_safe

CONTROL_KINDS = (
    "elimination",
    "substitution",
    "engineering",
    "administrative",
    "ppe",
)


class JhaActionsMixin(PageMixin):
    def _jha(self, conn: Connection, jha_pk: str) -> Row | None:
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

    def _jha_refusal(self, j: Row, errors: list[str]) -> Response:
        return self.html(
            "Job hazard analysis",
            self.errors_block(errors)
            + f"<p><a href='/jha/{j['id']}'>Back to {esc(j['jha_id'])}</a></p>",
        )

    def _jha_action(self, conn: Connection, j: Row, f: Fields) -> Response:
        form = f.get("form", "").strip()

        def get(k: str) -> str:
            return f.get(k, "").strip()

        if form == "add_step":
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
        if form == "review":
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
                errors.append(
                    f"review_date '{get('review_date')}' is not a valid date."
                )
            elif get("review_date") and get("review_date") < j["prepared_date"]:
                errors.append(
                    f"review_date {get('review_date')} is before "
                    f"prepared_date {j['prepared_date']}."
                )
            future = self.future_event_date_error(get("review_date"), "review_date")
            if future:
                errors.append(future)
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
        if form == "sign":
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
        if form == "revise":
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
        if form in ("withdraw", "restore"):
            errors = []
            if form == "withdraw" and j["status"] == "withdrawn":
                errors.append(f"{j['jha_id']} is already withdrawn.")
            if form == "restore" and j["status"] != "withdrawn":
                errors.append(f"{j['jha_id']} is {j['status']}, not withdrawn.")
            for k in ("reason", "actor", "event_date"):
                if not get(k):
                    errors.append(f"{k} is empty; enter it.")
            if get("event_date") and not self.valid_date(get("event_date")):
                errors.append(f"event_date '{get('event_date')}' is not a valid date.")
            future = self.future_event_date_error(get("event_date"))
            if future:
                errors.append(future)
            if errors:
                return self._jha_refusal(j, errors)
            if form == "withdraw":
                conn.execute(
                    "UPDATE job_hazard_analyses SET prev_status=status, "
                    "status='withdrawn' WHERE id=?",
                    (j["id"],),
                )
                event = "withdrawn"
            else:
                conn.execute(
                    "UPDATE job_hazard_analyses SET status=prev_status, "
                    "prev_status='' WHERE id=?",
                    (j["id"],),
                )
                event = "restored"
            self._jha_history(
                conn,
                j["id"],
                j["revision"],
                event,
                get("actor"),
                get("event_date"),
                get("reason"),
            )
            return self.redirect(f"/jha/{j['id']}")
        return self._jha_refusal(j, [f"Unknown form '{form}'; nothing was saved."])

    # -- export ----------------------------------------------------------
    def jha_csv(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        jha_pk: str,
    ) -> Response:
        j = self._jha(conn, jha_pk)
        if j is None:
            return self.html(
                "Job hazard analysis", "<h1>Not found</h1>", "404 Not Found"
            )
        steps = conn.execute(
            "SELECT * FROM jha_steps WHERE jha_id=? ORDER BY step_no", (j["id"],)
        ).fetchall()
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "jha_id",
                "site",
                "task",
                "location",
                "status",
                "revision",
                "prepared_by",
                "prepared_date",
                "reviewer",
                "review_date",
                "signer",
                "sign_date",
                "review_due_date",
                "step_no",
                "step",
                "hazard",
                "control_kind",
                "controls",
                "responsible",
            ]
        )
        for s in steps:
            writer.writerow(
                [
                    _csv_safe(str(v))
                    for v in (
                        j["jha_id"],
                        j["site_name"],
                        j["task"],
                        j["location"],
                        j["status"],
                        j["revision"],
                        j["prepared_by"],
                        j["prepared_date"],
                        j["reviewer"],
                        j["review_date"],
                        j["signer"],
                        j["sign_date"],
                        j["review_due_date"],
                        s["step_no"],
                        s["step"],
                        s["hazard"],
                        s["control_kind"],
                        s["controls"],
                        s["responsible"],
                    )
                ]
            )
        return self.download(f"{j['jha_id']}-rev{j['revision']}.csv", buf.getvalue())
