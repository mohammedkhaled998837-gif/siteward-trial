"""Correction pages for inspections, observations and photos."""

from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, Files, Response, esc, field_changes
from .correct_observations import (
    CorrectObservationsMixin,
    identical_live_observation,
    identical_observation_error,
)

__all__ = [
    "CorrectInspectionsMixin",
    "identical_live_observation",
    "identical_observation_error",
]
from .correct_photos import CorrectPhotosMixin


class CorrectInspectionsMixin(CorrectObservationsMixin, CorrectPhotosMixin):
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

    def _written_reason(self, f: Fields, verb: str) -> tuple[str, str | None]:
        # Restore/reopen undo a recorded state, so they carry a
        # written reason like withdraw does; guard as typed so a
        # trailing VT/FF/NEL is not hidden by strip.
        raw = f.get("reason", "")
        reason = raw.strip()
        problem = self._too_long(f"{verb} reason", reason, 10000) or (
            self._control_char(f"{verb} reason", raw, True)
        )
        if problem:
            return reason, problem
        if not reason:
            done = "restored" if verb == "Restore" else "reopened"
            return reason, (
                f"{verb} reason is required — write why this is being "
                f"{done}. Nothing was changed."
            )
        return reason, None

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
            changes = field_changes(insp, new_values)
            if not changes:
                # Resubmitting the edit form with the recorded
                # values is not an edit: refuse it by name
                # instead of writing a false "edited" audit line.
                return self._refusal(
                    "Inspection",
                    (
                        f"Inspection #{inspection_id} already stands "
                        "with these values; nothing was changed."
                    ),
                )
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
                "; ".join(changes),
                on=self.today_fn(),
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
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "withdrawn",
                reason,
                on=self.today_fn(),
            )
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
            reason, problem = self._written_reason(f, "Restore")
            if problem:
                return self._refusal("Inspection", problem)
            # Restoring brings the round back live at its site,
            # so the same site-life rule as recording it applies
            # to its date: a round dated after the site closed
            # (withdrawn before closure, so closure was not
            # blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (insp["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(insp["inspection_date"]), "inspection"
            )
            if problem:
                return self._refusal("Inspection", problem)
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
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "restored",
                "withdraw was: "
                f"{self._first_withdraw_reason(conn, 'inspection', inspection_id)}"
                f" — {reason}",
                on=self.today_fn(),
            )
        return self.redirect(f"/inspections/{inspection_id}")
