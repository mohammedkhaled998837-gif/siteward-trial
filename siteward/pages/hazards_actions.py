"""Hazard report action pages: convert, edit, withdraw."""

from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, Files, PageMixin, Response
from .hazards_common import KINDS


class HazardsActionsMixin(PageMixin):
    if TYPE_CHECKING:

        def _hazard_errors(
            self, conn: Connection, values: dict[str, str], *, with_id: bool
        ) -> list[str]: ...

        @staticmethod
        def _hazard_values(f: Fields) -> dict[str, str]: ...

    def hazard_convert(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_pk: str,
    ) -> Response:
        row = conn.execute(
            "SELECT * FROM hazard_reports WHERE id=?", (report_pk,)
        ).fetchone()
        if row is None:
            return self.html("Report", "<h1>Report not found</h1>", "404 Not Found")
        if row["withdrawn"]:
            return self.html(
                "Convert report",
                "<h1>Convert report</h1>"
                + self.errors_block(
                    [
                        (
                            f"Report {row['report_id']} is withdrawn "
                            f"({row['withdraw_reason']}); restore it before "
                            "converting. Nothing was saved."
                        )
                    ]
                ),
                "400 Bad Request",
            )
        if row["action_id"]:
            return self.html(
                "Convert report",
                "<h1>Convert report</h1>"
                + self.errors_block(
                    [
                        (
                            f"Report {row['report_id']} is already converted "
                            f"to action #{row['action_id']}; converting again "
                            "would count the same work twice. Nothing was saved."
                        )
                    ]
                ),
                "400 Bad Request",
            )
        title = f.get("title", "").strip()
        owner = f.get("owner", "").strip()
        due = f.get("due_date", "").strip()
        errors = []
        if not title:
            errors.append("What must be done is required.")
        if not owner:
            errors.append("Owner (a named person) is required.")
        if not due:
            errors.append("Due date is required.")
        elif not self.valid_date(due):
            errors.append(f"Due date '{due}' is not a valid date.")
        else:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (row["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, due, "corrective action")
            if problem:
                errors.append(problem)
        if errors:
            return self.html(
                "Convert report",
                "<h1>Convert report</h1>" + self.errors_block(errors),
                "400 Bad Request",
            )
        cur = conn.execute(
            "INSERT INTO actions(title,description,site_id,owner,due_date,"
            "hazard_report_id,created_date) VALUES(?,?,?,?,?,?,?)",
            (
                title,
                (
                    f"From {KINDS[row['kind']].lower()} report "
                    f"{row['report_id']}: {row['description']}"
                ),
                row["site_id"],
                owner,
                due,
                row["id"],
                self.today_fn().isoformat(),
            ),
        )
        action_id = cur.lastrowid
        linked = conn.execute(
            "UPDATE hazard_reports SET action_id=? "
            "WHERE id=? AND action_id IS NULL AND withdrawn=0",
            (action_id, row["id"]),
        )
        if linked.rowcount != 1:  # pragma: no cover - guarded above
            raise RuntimeError("report changed while converting")
        store.log_action(
            conn,
            int(action_id or 0),
            "assigned",
            f"Owner {owner}, due {due}, from report {row['report_id']}",
        )
        store.audit(
            conn,
            "hazard_report",
            row["id"],
            "converted",
            f"{row['report_id']} -> action #{action_id}",
        )
        return self.redirect(f"/actions/{action_id}")

    def hazard_edit(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_pk: str,
    ) -> Response:
        row = conn.execute(
            "SELECT * FROM hazard_reports WHERE id=?", (report_pk,)
        ).fetchone()
        if row is None:
            return self.html("Report", "<h1>Report not found</h1>", "404 Not Found")
        if row["withdrawn"]:
            return self.html(
                "Correct report",
                "<h1>Correct report</h1>"
                + self.errors_block(
                    ["A withdrawn report is restored before it is corrected."]
                ),
                "400 Bad Request",
            )
        values = self._hazard_values(f)
        values["report_id"] = row["report_id"]
        errors = self._hazard_errors(conn, values, with_id=False)
        if row["action_id"] and values["site_id"] != str(row["site_id"]):
            errors.append(
                "This report is converted to an action at its own site; "
                "the report cannot move to another site away from it."
            )
        if errors:
            return self.html(
                "Correct report",
                "<h1>Correct report</h1>" + self.errors_block(errors),
                "400 Bad Request",
            )
        conn.execute(
            "UPDATE hazard_reports SET kind=?,site_id=?,reported_date=?,"
            "reporter=?,location=?,description=?,immediate_action=? "
            "WHERE id=?",
            (
                values["kind"],
                values["site_id"],
                values["reported_date"],
                values["reporter"],
                values["location"],
                values["description"],
                values["immediate_action"],
                row["id"],
            ),
        )
        store.audit(conn, "hazard_report", row["id"], "corrected", row["report_id"])
        return self.redirect(f"/hazards/{row['id']}")

    def hazard_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_pk: str,
        verb: str,
    ) -> Response:
        row = conn.execute(
            "SELECT * FROM hazard_reports WHERE id=?", (report_pk,)
        ).fetchone()
        if row is None:
            return self.html("Report", "<h1>Report not found</h1>", "404 Not Found")
        if verb == "restore":
            if not row["withdrawn"]:
                return self.html(
                    "Restore report",
                    "<h1>Restore report</h1>"
                    + self.errors_block(["This report is not withdrawn."]),
                    "400 Bad Request",
                )
            conn.execute(
                "UPDATE hazard_reports SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (row["id"],),
            )
            store.audit(conn, "hazard_report", row["id"], "restored", row["report_id"])
            return self.redirect(f"/hazards/{row['id']}")
        reason = f.get("reason", "").strip()
        errors = []
        if row["withdrawn"]:
            errors.append("This report is already withdrawn.")
        if row["action_id"]:
            errors.append(
                f"This report is converted to action #{row['action_id']}; "
                "withdraw that action on its screen instead, so the "
                "report and the work stay linked."
            )
        if not reason:
            errors.append("A reason is required to withdraw a report.")
        if errors:
            return self.html(
                "Withdraw report",
                "<h1>Withdraw report</h1>" + self.errors_block(errors),
                "400 Bad Request",
            )
        conn.execute(
            "UPDATE hazard_reports SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (reason, row["id"]),
        )
        store.audit(
            conn,
            "hazard_report",
            row["id"],
            "withdrawn",
            f"{row['report_id']}: {reason}",
        )
        return self.redirect(f"/hazards/{row['id']}")
