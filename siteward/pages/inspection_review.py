"""inspection review page."""

import json
from typing import TYPE_CHECKING, cast

from .. import store
from .common import Connection, Fields, Files, Response
from .inspection_review_actions import InspectionReviewActionsMixin


class InspectionReviewMixin(InspectionReviewActionsMixin):
    if TYPE_CHECKING:
        # Provided by InspectionsMixin in the combined app.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def _round_snapshot(self, conn: Connection, inspection_id: str | int) -> str:
        observations = [
            dict(o)
            for o in conn.execute(
                "SELECT * FROM observations WHERE inspection_id=? ORDER BY id",
                (inspection_id,),
            )
        ]
        return json.dumps(observations)

    def inspection_review(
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
            "SELECT i.*, s.name site_name FROM inspections i "
            "JOIN sites s ON s.id=i.site_id WHERE i.id=?",
            (inspection_id,),
        ).fetchone()
        if insp is None or method != "POST":
            return self.redirect("/inspections")
        today = self.today_fn().isoformat()
        if verb == "correct-submitter":
            submitted_by = f.get("submitted_by", "").strip()
            reason = f.get("reason", "").strip()
            errors = []
            if not insp["submitted_by"]:
                errors.append(
                    "This round has not been submitted, so it has no "
                    "submitter name to correct yet. Nothing was saved."
                )
            if not submitted_by:
                errors.append("Submitted by (a named person) is required.")
            elif submitted_by == insp["submitted_by"]:
                errors.append(
                    f"{submitted_by} is already the recorded submitter; "
                    "nothing was saved."
                )
            if not reason:
                errors.append("Reason for the correction is required.")
            for label, value, raw, limit in (
                ("Submitted by", submitted_by, f.get("submitted_by", ""), 300),
                ("Reason for the correction", reason, f.get("reason", ""), 10000),
            ):
                problem = self._too_long(label, value, limit)
                if problem:
                    errors.append(problem)
                problem = self._control_char(label, raw, limit > 300)
                if problem:
                    errors.append(problem)
            if errors:
                return self._inspection_errors(errors)
            cur = conn.execute(
                "UPDATE inspections SET submitted_by=? WHERE id=? AND submitted_by=?",
                (submitted_by, inspection_id, insp["submitted_by"]),
            )
            if cur.rowcount != 1:
                return self._inspection_errors(
                    [
                        (
                            "This round changed under another submission; "
                            "the recorded submitter was not overwritten."
                        )
                    ]
                )
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "submitter corrected",
                f"version {insp['version']} submitter "
                f"{insp['submitted_by']} -> {submitted_by}: {reason}",
                on=self.today_fn(),
            )
            return self.redirect(f"/inspections/{inspection_id}")
        if verb == "submit":
            submitted_by = f.get("submitted_by", "").strip()
            errors = []
            if insp["status"] != "done":
                errors.append("Finish the round before submitting it for review.")
            if insp["review_status"] in ("submitted", "returned"):
                errors.append(f"This round is already {insp['review_status']}.")
            if not submitted_by:
                errors.append("Submitted by (a named person) is required.")
            problem = self._too_long("Submitted by", submitted_by, 300)
            if problem:
                errors.append(problem)
            # As typed, not stripped: strip removes VT/FF/NEL and
            # would silently trim a pasted binary column shift into
            # a clean name instead of naming it.
            problem = self._control_char("Submitted by", f.get("submitted_by", ""))
            if problem:
                errors.append(problem)
            if errors:
                return self._inspection_errors(errors)
            conn.execute(
                "UPDATE inspections SET review_status='submitted', "
                "submitted_by=?, submitted_date=?, snapshot=? WHERE id=?",
                (
                    submitted_by,
                    today,
                    self._round_snapshot(conn, inspection_id),
                    inspection_id,
                ),
            )
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "submitted",
                f"version {insp['version']} submitted by {submitted_by}",
                on=self.today_fn(),
            )
            return self.redirect(f"/inspections/{inspection_id}")
        if verb == "return":
            reason = f.get("reason", "").strip()
            returned_by = f.get("returned_by", "").strip()
            errors = []
            if insp["review_status"] != "submitted":
                errors.append("Only a submitted round can be returned.")
            if not reason:
                errors.append("A written return reason is required.")
            if not returned_by:
                errors.append("Returned by (a named person) is required.")
            for label, value, raw, limit in (
                ("Return reason", reason, f.get("reason", ""), 10000),
                ("Returned by", returned_by, f.get("returned_by", ""), 300),
            ):
                problem = self._too_long(label, value, limit)
                if problem:
                    errors.append(problem)
                # Guard the typed value: strip hides VT/FF/NEL.
                problem = self._control_char(label, raw, limit > 300)
                if problem:
                    errors.append(problem)
            if errors:
                return self._inspection_errors(errors)
            conn.execute(
                "UPDATE inspections SET review_status='returned', "
                "return_reason=?, returned_by=?, returned_date=?, "
                "rework_started=0 WHERE id=?",
                (reason, returned_by, today, inspection_id),
            )
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "returned",
                f"version {insp['version']} returned by {returned_by}: {reason}",
                on=self.today_fn(),
            )
            return self.redirect(f"/inspections/{inspection_id}")
        if verb == "recall-return":
            if not f.get("reason", "").strip():
                return self._inspection_errors(
                    [("A reason is required to recall the return. Nothing was saved.")]
                )
            problem = self._too_long(
                "Recall reason", f.get("reason", "").strip(), 10000
            )
            if problem:
                return self._inspection_errors([problem])
            problem = self._control_char("Recall reason", f.get("reason", ""), True)
            if problem:
                return self._inspection_errors([problem])
            if insp["review_status"] != "returned":
                return self._inspection_errors(
                    [
                        (
                            "Only a returned round can have its return "
                            "recalled. Nothing was saved."
                        )
                    ]
                )
            if insp["rework_started"]:
                return self._inspection_errors(
                    [
                        (
                            "Rework has already started on this round, so "
                            "the return cannot be recalled. Resubmit the "
                            "rework or withdraw it instead. Nothing was "
                            "saved."
                        )
                    ]
                )
            conn.execute(
                "UPDATE inspections SET review_status='submitted', "
                "return_reason='', returned_by='', returned_date='' "
                "WHERE id=?",
                (inspection_id,),
            )
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "return recalled",
                f.get("reason", "").strip(),
                on=self.today_fn(),
            )
            return self.redirect(f"/inspections/{inspection_id}")
        if verb == "resubmit":
            submitted_by = f.get("submitted_by", "").strip()
            if insp["review_status"] != "returned":
                return self._inspection_errors(
                    [
                        (
                            "Only a returned round can be resubmitted as a "
                            "new version. Nothing was saved."
                        )
                    ]
                )
            if not submitted_by:
                return self._inspection_errors(
                    [("Submitted by (a named person) is required. Nothing was saved.")]
                )
            problem = self._too_long("Submitted by", submitted_by, 300)
            if problem:
                return self._inspection_errors([problem])
            problem = self._control_char("Submitted by", f.get("submitted_by", ""))
            if problem:
                return self._inspection_errors([problem])
            snapshot = {o["id"]: o for o in json.loads(insp["snapshot"] or "[]")}
            current = conn.execute(
                "SELECT * FROM observations WHERE inspection_id=? ORDER BY id",
                (inspection_id,),
            ).fetchall()
            cur = conn.execute(
                "INSERT INTO inspections(site_id,inspection_date,"
                "inspector,area,status,notes,round_id,version,"
                "review_status,submitted_by,submitted_date) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    insp["site_id"],
                    insp["inspection_date"],
                    insp["inspector"],
                    insp["area"],
                    "done",
                    insp["notes"],
                    insp["round_id"] or insp["id"],
                    insp["version"] + 1,
                    "submitted",
                    submitted_by,
                    today,
                ),
            )
            v2_id = cur.lastrowid
            for obs in current:
                if obs["id"] in snapshot:
                    copy = conn.execute(
                        "INSERT INTO observations(inspection_id,site_id,"
                        "observed_date,observer,location,severity,"
                        "description,status,closure_note,withdrawn,"
                        "origin_observation_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            v2_id,
                            obs["site_id"],
                            obs["observed_date"],
                            obs["observer"],
                            obs["location"],
                            obs["severity"],
                            obs["description"],
                            obs["status"],
                            obs["closure_note"],
                            obs["withdrawn"],
                            obs["id"],
                        ),
                    )
                    for photo in conn.execute(
                        "SELECT * FROM photos WHERE observation_id=?", (obs["id"],)
                    ):
                        conn.execute(
                            "INSERT INTO photos(observation_id,kind,"
                            "filename,content_type,data) VALUES(?,?,?,?,?)",
                            (
                                copy.lastrowid,
                                photo["kind"],
                                photo["filename"],
                                photo["content_type"],
                                photo["data"],
                            ),
                        )
                    original = snapshot[obs["id"]]
                    conn.execute(
                        "UPDATE observations SET observed_date=?, "
                        "observer=?, location=?, severity=?, "
                        "description=?, status=?, closure_note=?, "
                        "withdrawn=? WHERE id=?",
                        (
                            original["observed_date"],
                            original["observer"],
                            original["location"],
                            original["severity"],
                            original["description"],
                            original["status"],
                            original["closure_note"],
                            original["withdrawn"],
                            obs["id"],
                        ),
                    )
                else:
                    conn.execute(
                        "UPDATE observations SET inspection_id=? WHERE id=?",
                        (v2_id, obs["id"]),
                    )
            conn.execute(
                "UPDATE inspections SET review_status='superseded', "
                "rework_started=0 WHERE id=?",
                (inspection_id,),
            )
            conn.execute(
                "UPDATE inspections SET snapshot=? WHERE id=?",
                (self._round_snapshot(conn, cast(int, v2_id)), v2_id),
            )
            store.audit(
                conn,
                "inspection",
                v2_id,
                "resubmitted",
                f"round {insp['round_id'] or insp['id']} version "
                f"{insp['version'] + 1} resubmitted by {submitted_by} "
                f"after return: {insp['return_reason']}. Version "
                f"{insp['version']} is preserved beside it; actions "
                "spawned from it were not duplicated.",
                on=self.today_fn(),
            )
            return self.redirect(f"/inspections/{v2_id}")
        if verb == "withdraw-rework":
            reason = f.get("reason", "").strip()
            if insp["version"] < 2 or insp["withdrawn"]:
                return self._inspection_errors(
                    [
                        (
                            "Only a reworked version can be withdrawn back "
                            "to the previous version. Nothing was saved."
                        )
                    ]
                )
            if not reason:
                return self._inspection_errors(
                    [
                        (
                            "A reason is required to withdraw the rework. "
                            "Nothing was saved."
                        )
                    ]
                )
            problem = self._too_long("Withdraw reason", reason, 10000)
            if problem:
                return self._inspection_errors([problem])
            problem = self._control_char("Withdraw reason", f.get("reason", ""), True)
            if problem:
                return self._inspection_errors([problem])
            conn.execute(
                "UPDATE inspections SET withdrawn=1, "
                "review_status='withdrawn' WHERE id=?",
                (inspection_id,),
            )
            previous = conn.execute(
                "SELECT * FROM inspections WHERE round_id=? AND version=?",
                (insp["round_id"], insp["version"] - 1),
            ).fetchone()
            if previous:
                conn.execute(
                    "UPDATE inspections SET review_status='returned', "
                    "rework_started=0 WHERE id=?",
                    (previous["id"],),
                )
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "rework withdrawn",
                f"version {insp['version']} withdrawn: {reason}",
                on=self.today_fn(),
            )
            target = previous["id"] if previous else inspection_id
            return self.redirect(f"/inspections/{target}")
        if verb == "spawned-actions":
            return self._review_spawned_actions(conn, f, insp, inspection_id, today)
        return self.redirect("/inspections")
