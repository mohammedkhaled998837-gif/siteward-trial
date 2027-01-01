"""Incident withdraw/restore, split from correct_records.py
by job; CorrectRecordsMixin inherits this."""

from .. import store
from .action_form_common import TextGuardMixin
from .common import Connection, Fields, Files, Response, esc


class CorrectRecordsIncidentMixin(TextGuardMixin):
    def incident_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        incident_id: str,
        verb: str,
    ) -> Response:
        incident = conn.execute(
            "SELECT withdrawn, withdraw_reason, case_number, site_id, "
            "incident_date FROM incidents WHERE id=?",
            (incident_id,),
        ).fetchone()
        if incident is None:
            return self.html(
                "Not found",
                f"<h1>Case #{esc(incident_id)} not found</h1><p>Nothing changed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect(f"/incidents/{incident_id}")
        if verb == "withdraw":
            raw_reason = f.get("reason", "")
            reason = raw_reason.strip()
            if not reason:
                return self.html(
                    "Case",
                    self.errors_block(["A reason is required to withdraw a case."]),
                )
            problem = self._control_char(
                "Withdraw reason", raw_reason, long_text=True
            ) or self._too_long("Withdraw reason", reason, 10000)
            if problem:
                return self.html("Case", self.errors_block([problem]))
            if incident["withdrawn"]:
                return self.html(
                    "Case",
                    self.errors_block(
                        [
                            (
                                f"Case #{incident_id} was already withdrawn: "
                                f"{incident['withdraw_reason']}. Nothing was "
                                "saved; the original reason stands."
                            )
                        ]
                    ),
                )
            live = conn.execute(
                "SELECT followup_id FROM incident_followups "
                "WHERE incident_id=? AND withdrawn=0 ORDER BY id LIMIT 1",
                (incident_id,),
            ).fetchone()
            if live is not None:
                return self.html(
                    "Case",
                    self.errors_block(
                        [
                            (
                                f"Case {incident['case_number'] or incident_id} "
                                "still has "
                                f"live follow-up {live['followup_id']}; "
                                "withdraw that item on its screen first, "
                                "so the case and its follow-up stay "
                                "linked. Nothing was saved."
                            )
                        ]
                    ),
                )
            conn.execute(
                "UPDATE incidents SET withdrawn=1, withdraw_reason=? "
                "WHERE id=? AND withdrawn=0",
                (reason, incident_id),
            )
            store.audit(
                conn, "incident", incident_id, "withdrawn", reason, on=self.today_fn()
            )
        else:
            if not incident["withdrawn"]:
                return self.html(
                    "Case",
                    self.errors_block(
                        [
                            (
                                f"Case #{incident_id} is not withdrawn, so it "
                                "cannot be restored. Nothing was saved."
                            )
                        ]
                    ),
                )
            # Restoring brings the case back live at its site, so
            # the same site-life rule as recording it applies: a
            # case dated after the site closed (withdrawn before
            # closure, so closure was not blocked) or before it
            # opened stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (incident["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(incident["incident_date"]), "case")
            if problem:
                return self.html(
                    "Case",
                    self.errors_block([f"{problem} The case stays withdrawn."]),
                )
            conn.execute(
                "UPDATE incidents SET withdrawn=0, withdraw_reason='' "
                "WHERE id=? AND withdrawn=1",
                (incident_id,),
            )
            store.audit(conn, "incident", incident_id, "restored", on=self.today_fn())
        return self.redirect(f"/incidents/{incident_id}")
