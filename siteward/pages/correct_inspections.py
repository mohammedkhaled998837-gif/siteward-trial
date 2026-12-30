"""Correction pages for inspections, observations and photos."""

from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, Files, Response, esc, field_changes
from .correct_photos import CorrectPhotosMixin


class CorrectInspectionsMixin(CorrectPhotosMixin):
    @staticmethod
    def _first_withdraw_reason(conn: Connection, entity: str, entity_id: str) -> str:
        row = conn.execute(
            "SELECT detail FROM audit_log WHERE entity=? AND entity_id=? "
            "AND event='withdrawn' ORDER BY id DESC LIMIT 1",
            (entity, str(entity_id)),
        ).fetchone()
        return row["detail"] if row and row["detail"] else "no reason recorded"

    def _refusal(self, title: str, message: str) -> Response:
        return self.html(title, self.errors_block([message]))

    def _already_withdrawn(self, conn: Connection, entity_id: str, label: str) -> str:
        reason = self._first_withdraw_reason(conn, label.lower(), entity_id)
        return (
            f"{label} #{entity_id} is already withdrawn ({reason}); "
            "nothing was changed and the first reason stays in history."
        )

    if TYPE_CHECKING:

        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

        @staticmethod
        def _status_choice(value: str, empty_message: str) -> str | None: ...

        def _too_far_future(
            self, label: str, value: str | None, days: int | None, tail: str
        ) -> str | None: ...

    def inspection_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        inspection_id: str,
        verb: str,
    ) -> Response:
        insp = conn.execute(
            "SELECT * FROM inspections WHERE id=?", (inspection_id,)
        ).fetchone()
        if insp is None:
            return self.html(
                "Not found",
                f"<h1>Inspection #{esc(inspection_id)} not found</h1>"
                "<p>Nothing changed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/inspections")
        if verb == "withdraw" and insp["withdrawn"]:
            return self._refusal(
                "Inspection",
                self._already_withdrawn(conn, inspection_id, "Inspection"),
            )
        if verb in ("edit", "withdraw") and self.round_read_only(insp):
            return self.round_refusal(insp)
        if verb == "restore" and insp["review_status"] in ("superseded", "withdrawn"):
            return self.round_refusal(insp)
        if verb == "edit":
            errors: list[str] = []
            if not f.get("inspector", "").strip():
                errors.append("Inspector name is required.")
            if not f.get("inspection_date"):
                errors.append("Inspection date is required.")
            if not f.get("site_id"):
                errors.append("Choose a site — a cleared site is not filled back in.")
            problem = self._status_choice(
                f.get("status", ""), "Choose a status (planned or done)."
            )
            if problem:
                errors.append(problem)
            for label, value, limit in (
                ("Inspector", f.get("inspector", ""), 300),
                ("Area / trade", f.get("area", ""), 300),
                ("Notes", f.get("notes", ""), 10000),
            ):
                problem = self._too_long(label, value.strip(), limit)
                if problem:
                    errors.append(problem)
                # Read as typed: strip would hide a trailing
                # whitespace control character (VT/FF/NEL).
                problem = self._control_char(label, value, limit > 300)
                if problem:
                    errors.append(problem)
            if f.get("inspection_date") and not self.valid_date(f["inspection_date"]):
                errors.append(
                    f"inspection_date '{f['inspection_date']}' is not "
                    "a valid date. Nothing was saved."
                )
            elif f.get("status") == "done":
                # Same chosen horizon as creating a done round.
                problem = self._too_far_future(
                    "inspection_date",
                    f.get("inspection_date"),
                    store.future_horizon_days(conn),
                    "this round cannot already be done; plan it instead",
                )
                if problem:
                    errors.append(problem)
            else:
                problem = self._too_far_future(
                    "inspection_date",
                    f.get("inspection_date"),
                    3650,
                    "this cannot be a planned round date",
                )
                if problem:
                    errors.append(problem)
            target_site = (
                conn.execute(
                    "SELECT * FROM sites WHERE id=?", (f["site_id"],)
                ).fetchone()
                if f.get("site_id")
                else None
            )
            if f.get("site_id") and target_site is None:
                errors.append(
                    f"Site #{f['site_id']} does not exist — choose "
                    "an existing site from the list. Nothing was "
                    "saved."
                )
            elif target_site is not None and self.valid_date(
                f.get("inspection_date", "")
            ):
                # Moving the round re-checks the new site's life
                # against its date, like creating it there would.
                problem = self.lifecycle_error(
                    target_site, f["inspection_date"], "inspection"
                )
                if problem:
                    errors.append(problem + " Nothing was saved.")
            if errors:
                return self.html("Inspection", self.errors_block(errors))
            new_values: dict[str, str | int] = {
                "site_id": int(f["site_id"]),
                "inspection_date": f["inspection_date"],
                "inspector": f["inspector"].strip(),
                "area": f.get("area", "").strip(),
                "status": f["status"],
                "notes": f.get("notes", "").strip(),
            }
            conn.execute(
                "UPDATE inspections SET site_id=?, inspection_date=?, "
                "inspector=?, area=?, status=?, notes=? WHERE id=?",
                (*new_values.values(), inspection_id),
            )
            if int(f["site_id"]) != insp["site_id"]:
                # The constraint travels with the move: observations
                # recorded in this round, and corrective actions
                # spawned from them, belong to the new site too —
                # never left recorded at the old establishment.
                conn.execute(
                    "UPDATE observations SET site_id=? WHERE inspection_id=?",
                    (int(f["site_id"]), inspection_id),
                )
                conn.execute(
                    "UPDATE actions SET site_id=? WHERE observation_id IN "
                    "(SELECT id FROM observations WHERE inspection_id=?)",
                    (int(f["site_id"]), inspection_id),
                )
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "edited",
                "; ".join(field_changes(insp, new_values)) or "no field changed",
            )
        elif verb == "withdraw":
            reason = f.get("reason", "").strip()
            # Guard as typed: strip would hide a trailing VT/FF/NEL.
            problem = self._too_long("Withdraw reason", reason, 10000) or (
                self._control_char("Withdraw reason", f.get("reason", ""), True)
            )
            if problem:
                return self.html("Inspection", self.errors_block([problem]))
            if insp["withdrawn"]:
                return self._refusal(
                    "Inspection",
                    self._already_withdrawn(conn, inspection_id, "Inspection"),
                )
            if not reason:
                return self._refusal(
                    "Inspection",
                    (
                        "Withdraw reason is required — write why this "
                        "round is being withdrawn. Nothing was changed."
                    ),
                )
            cur = conn.execute(
                "UPDATE inspections SET withdrawn=1 WHERE id=? AND withdrawn=0",
                (inspection_id,),
            )
            if cur.rowcount != 1:
                return self._refusal(
                    "Inspection",
                    self._already_withdrawn(conn, inspection_id, "Inspection"),
                )
            store.audit(conn, "inspection", inspection_id, "withdrawn", reason)
        else:
            if not insp["withdrawn"]:
                return self._refusal(
                    "Inspection",
                    (
                        f"Inspection #{inspection_id} is not withdrawn, "
                        "so there is nothing to restore. "
                        "Nothing was changed."
                    ),
                )
            cur = conn.execute(
                "UPDATE inspections SET withdrawn=0 WHERE id=? AND withdrawn=1",
                (inspection_id,),
            )
            if cur.rowcount != 1:
                return self._refusal(
                    "Inspection",
                    (
                        f"Inspection #{inspection_id} is not withdrawn, "
                        "so there is nothing to restore. "
                        "Nothing was changed."
                    ),
                )
            store.audit(conn, "inspection", inspection_id, "restored")
        return self.redirect(f"/inspections/{inspection_id}")

    def observation_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        observation_id: str,
        verb: str,
    ) -> Response:
        obs = conn.execute(
            "SELECT * FROM observations WHERE id=?", (observation_id,)
        ).fetchone()
        if obs is None:
            return self.html(
                "Not found",
                f"<h1>Observation #{esc(observation_id)} not found</h1>"
                "<p>Nothing changed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/inspections")
        if verb == "withdraw" and obs["withdrawn"]:
            return self._refusal(
                "Observation",
                self._already_withdrawn(conn, observation_id, "Observation"),
            )
        if obs["inspection_id"]:
            insp = conn.execute(
                "SELECT * FROM inspections WHERE id=?", (obs["inspection_id"],)
            ).fetchone()
            if insp is not None and self.round_read_only(insp):
                return self.round_refusal(insp)
        if verb == "edit":
            errors: list[str] = []
            if not f.get("description", "").strip():
                errors.append("Observation description is required.")
            for label, value, limit, long_text in (
                (
                    "Observation description",
                    f.get("description", ""),
                    10000,
                    True,
                ),
                ("Observer", f.get("observer", ""), 300, False),
                ("Where", f.get("location", ""), 300, False),
                ("Severity", f.get("severity", ""), 300, False),
            ):
                # Cap on the stripped value as before; the guard
                # reads the value as typed, because strip removes
                # VT/FF/NEL and would silently trim them away.
                problem = self._too_long(label, value.strip(), limit)
                if problem:
                    errors.append(problem)
                problem = self._control_char(label, value, long_text)
                if problem:
                    errors.append(problem)
            if not f.get("observed_date"):
                errors.append(
                    "Observation date is required — a cleared date is "
                    "not filled back in. Nothing changed."
                )
            elif not self.valid_date(f["observed_date"]):
                errors.append(
                    f"observed_date '{f['observed_date']}' is not a "
                    "valid date. Nothing was saved."
                )
            else:
                # Same chosen horizon as recording the finding.
                problem = self._too_far_future(
                    "observed_date",
                    f["observed_date"],
                    store.future_horizon_days(conn),
                    "this cannot already have been observed",
                )
                if problem:
                    errors.append(problem)
            if errors:
                return self.html("Observation", self.errors_block(errors))
            if obs["inspection_id"]:
                conn.execute(
                    "UPDATE inspections SET rework_started=1 WHERE id=? "
                    "AND review_status='returned'",
                    (obs["inspection_id"],),
                )
            new_values: dict[str, str | int] = {
                "description": f["description"].strip(),
                "location": f.get("location", "").strip(),
                "severity": f.get("severity", "").strip(),
                "observer": f.get("observer", "").strip(),
                "observed_date": f["observed_date"],
            }
            conn.execute(
                "UPDATE observations SET description=?, location=?, "
                "severity=?, observer=?, observed_date=? WHERE id=?",
                (*new_values.values(), observation_id),
            )
            store.audit(
                conn,
                "observation",
                observation_id,
                "edited",
                "; ".join(field_changes(obs, new_values)) or "no field changed",
            )
        elif verb == "withdraw":
            reason = f.get("reason", "").strip()
            # Guard as typed: strip would hide a trailing VT/FF/NEL.
            problem = self._too_long("Withdraw reason", reason, 10000) or (
                self._control_char("Withdraw reason", f.get("reason", ""), True)
            )
            if problem:
                return self.html("Observation", self.errors_block([problem]))
            if obs["withdrawn"]:
                return self._refusal(
                    "Observation",
                    self._already_withdrawn(conn, observation_id, "Observation"),
                )
            if not reason:
                return self._refusal(
                    "Observation",
                    (
                        "Withdraw reason is required — write why this "
                        "observation is being withdrawn. "
                        "Nothing was changed."
                    ),
                )
            cur = conn.execute(
                "UPDATE observations SET withdrawn=1 WHERE id=? AND withdrawn=0",
                (observation_id,),
            )
            if cur.rowcount != 1:
                return self._refusal(
                    "Observation",
                    self._already_withdrawn(conn, observation_id, "Observation"),
                )
            if obs["inspection_id"]:
                conn.execute(
                    "UPDATE inspections SET rework_started=1 WHERE id=? "
                    "AND review_status='returned'",
                    (obs["inspection_id"],),
                )
            store.audit(conn, "observation", observation_id, "withdrawn", reason)
        elif verb in ("restore", "reopen"):
            if verb == "restore" and not obs["withdrawn"]:
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} is not withdrawn, "
                        "so there is nothing to restore. "
                        "Nothing was changed."
                    ),
                )
            if verb == "reopen" and obs["status"] != "closed":
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} is not closed "
                        f"(status: {obs['status']}), so there is nothing "
                        "to reopen. Nothing was changed."
                    ),
                )
            if verb == "restore":
                cur = conn.execute(
                    "UPDATE observations SET withdrawn=0 WHERE id=? AND withdrawn=1",
                    (observation_id,),
                )
                event = "restored"
            else:
                cur = conn.execute(
                    "UPDATE observations SET status='open', closure_note='' "
                    "WHERE id=? AND status='closed'",
                    (observation_id,),
                )
                event = "reopened"
            if cur.rowcount != 1:
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} changed state "
                        "before this was recorded; nothing was changed."
                    ),
                )
            if obs["inspection_id"]:
                conn.execute(
                    "UPDATE inspections SET rework_started=1 WHERE id=? "
                    "AND review_status='returned'",
                    (obs["inspection_id"],),
                )
            store.audit(conn, "observation", observation_id, event)
        target = (
            f"/inspections/{obs['inspection_id']}"
            if obs["inspection_id"]
            else "/inspections"
        )
        return self.redirect(target)
