"""Hazard report withdraw/restore, split from
hazards_actions.py by job; HazardsActionsMixin inherits this,
so the combined class is unchanged.
"""

from .. import store
from .common import Connection, Fields, Files, PageMixin, Response
from .hazards_common import identical_live_hazard

__all__ = ["HazardsWithdrawMixin"]


class HazardsWithdrawMixin(PageMixin):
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
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (row["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(row["reported_date"]), "report")
            if problem:
                return self.html(
                    "Restore report",
                    "<h1>Restore report</h1>" + self.errors_block([problem]),
                    "400 Bad Request",
                )
            standing_id = identical_live_hazard(
                conn,
                {
                    name: str(row[name])
                    for name in (
                        "report_id",
                        "kind",
                        "site_id",
                        "reported_date",
                        "reporter",
                        "location",
                        "description",
                        "immediate_action",
                    )
                },
            )
            if standing_id:
                return self.html(
                    "Restore report",
                    "<h1>Restore report</h1>"
                    + self.errors_block(
                        [
                            (
                                f"This is identical to live report "
                                f"'{standing_id}', already recorded; "
                                "the same report is never recorded twice. "
                                "Nothing was saved."
                            )
                        ]
                    ),
                    "400 Bad Request",
                )
            conn.execute(
                "UPDATE hazard_reports SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (row["id"],),
            )
            store.audit(
                conn,
                "hazard_report",
                row["id"],
                "restored",
                f"{row['report_id']}: restored after withdrawal "
                f"({row['withdraw_reason']})",
                on=self.today_fn(),
            )
            return self.redirect(f"/hazards/{row['id']}")
        reason = f.get("reason", "").strip()
        errors = []
        if row["withdrawn"]:
            errors.append("This report is already withdrawn.")
        if row["action_id"]:
            action = conn.execute(
                "SELECT status FROM actions WHERE id=?", (row["action_id"],)
            ).fetchone()
            if action is None or action["status"] != "withdrawn":
                errors.append(
                    f"This report is converted to action #{row['action_id']}; "
                    "withdraw that action on its screen instead, so the "
                    "report and the work stay linked."
                )
            # An action already withdrawn leaves the report open
            # again with no live work carrying it, so the report
            # itself can be withdrawn like an unconverted one;
            # otherwise it would count open with no way out.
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
            on=self.today_fn(),
        )
        return self.redirect(f"/hazards/{row['id']}")
