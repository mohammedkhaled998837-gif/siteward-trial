"""Job hazard analysis actions: steps, review, sign-off, revision,
withdraw/restore, and CSV export.  See pages/jha.py for sources."""

import csv
import io

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell as _csv_safe

CONTROL_KINDS = (
    "elimination",
    "substitution",
    "engineering",
    "administrative",
    "ppe",
)


class JhaActionWithdrawMixin(PageMixin):
    def _jha(self, conn: Connection, jha_pk: str) -> Row | None:
        raise NotImplementedError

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

    def _jha_action_correct_location(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        errors = []
        if j["status"] == "withdrawn":
            errors.append(
                f"{j['jha_id']} is withdrawn; restore it before "
                "correcting the location."
            )
        for k in ("location", "reason", "actor", "event_date"):
            if not get(k):
                errors.append(f"{k} is empty; enter it.")
        if get("location") and get("location") == j["location"]:
            errors.append(
                f"location '{get('location')}' is already the "
                "recorded location; nothing was changed."
            )
        errors.extend(
            self._jha_correction_date_errors(
                get("event_date"), str(j["prepared_date"]), "prepared_date"
            )
        )
        if get("location") and j["status"] != "withdrawn":
            clash = self._identical_live_jha_error(conn, j, location=get("location"))
            if clash:
                errors.append(clash)
        if errors:
            return self._jha_refusal(j, errors)
        conn.execute(
            "UPDATE job_hazard_analyses SET location=? WHERE id=?",
            (get("location"), j["id"]),
        )
        self._jha_history(
            conn,
            j["id"],
            j["revision"],
            "location corrected",
            get("actor"),
            get("event_date"),
            f"Location {j['location']} -> {get('location')}. "
            f"Reason: {get('reason')}. Status, revision, task, "
            "review and sign-off unchanged.",
        )
        return self.redirect(f"/jha/{j['id']}")

    def _jha_action_withdraw_restore(
        self, conn: Connection, j: Row, f: Fields, form: str
    ) -> Response:
        def get(k: str) -> str:
            return f.get(k, "").strip()

        errors = []
        if form == "withdraw" and j["status"] == "withdrawn":
            errors.append(f"{j['jha_id']} is already withdrawn.")
        if form == "restore" and j["status"] != "withdrawn":
            errors.append(f"{j['jha_id']} is {j['status']}, not withdrawn.")
        if form == "restore" and j["status"] == "withdrawn":
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (j["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(j["prepared_date"]), "JHA")
            if problem:
                errors.append(problem)
            # A standing review/sign-off revives with the
            # analysis, so both moments must still fall inside
            # the site's life, not only the prepared date.
            for column, what in (
                ("review_date", "JHA review"),
                ("sign_date", "JHA sign-off"),
            ):
                if j[column]:
                    problem = self.lifecycle_error(site, str(j[column]), what)
                    if problem:
                        errors.append(problem)
            clash = self._identical_live_jha_error(conn, j)
            if clash:
                errors.append(clash)
        for k in ("reason", "actor", "event_date"):
            if not get(k):
                errors.append(f"{k} is empty; enter it.")
        if form == "withdraw":
            # The floor is the latest standing moment: the
            # analysis cannot leave the register dated
            # before it was prepared, reviewed, signed, or
            # revised into the standing revision.
            moments = [
                (str(j["prepared_date"]), "prepared_date"),
                (str(j["review_date"] or ""), "review_date"),
                (str(j["sign_date"] or ""), "sign_date"),
            ]
            revised = conn.execute(
                "SELECT event_date FROM jha_history WHERE jha_id=? "
                "AND event='revised' ORDER BY id DESC LIMIT 1",
                (j["id"],),
            ).fetchone()
            if revised is not None and revised["event_date"]:
                moments.append((str(revised["event_date"]), "revised_date"))
            floor_date, floor_label = max(moments)
            errors.extend(
                self._jha_correction_date_errors(
                    get("event_date"),
                    floor_date,
                    floor_label,
                    act="a withdrawal",
                    undoes="the analysis as it stands",
                )
            )
        else:
            withdrawn = conn.execute(
                "SELECT event_date FROM jha_history WHERE jha_id=? "
                "AND event='withdrawn' ORDER BY id DESC LIMIT 1",
                (j["id"],),
            ).fetchone()
            errors.extend(
                self._jha_correction_date_errors(
                    get("event_date"),
                    str(withdrawn["event_date"])
                    if withdrawn is not None and withdrawn["event_date"]
                    else "",
                    "withdrawn_date",
                    act="a restore",
                    undoes="the withdrawal it undoes",
                )
            )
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
        corrections = conn.execute(
            "SELECT event, actor, event_date, detail FROM jha_history "
            "WHERE jha_id=? AND (event LIKE '% corrected' "
            "OR event IN ('withdrawn', 'restored')) ORDER BY id",
            (j["id"],),
        ).fetchall()
        correction_note = "; ".join(
            str(c["detail"])
            if str(c["event"]).endswith(" corrected")
            else (f"{c['event']} {c['event_date']} by {c['actor']}: {c['detail']}")
            for c in corrections
        )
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
                "correction_note",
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
                        correction_note,
                    )
                ]
            )
        return self.download(f"{j['jha_id']}-rev{j['revision']}.csv", buf.getvalue())
