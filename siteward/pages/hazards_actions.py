"""Hazard report action pages: convert, edit, withdraw."""

from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, Files, Response
from .hazards_common import KINDS
from .hazards_withdraw import HazardsWithdrawMixin


class HazardsActionsMixin(HazardsWithdrawMixin):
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
        elif due < str(row["reported_date"]):
            errors.append(
                f"Due date {due} is before report {row['report_id']} "
                f"was reported on {row['reported_date']}; a corrective "
                "action cannot fall due before the report that raised "
                "it. Nothing was saved."
            )
        else:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (row["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, due, "corrective action")
            if problem:
                errors.append(problem)
        duplicate_action = None
        if title and owner and self.valid_date(due):
            # Converting into an identical open action (same title,
            # site, owner and due date) would count the same work
            # twice, exactly as creating it by hand would; the same
            # separate-work tick and reason are required here.
            duplicate_action = self.find_duplicate_action(
                conn, title, owner, row["site_id"], due
            )
            if duplicate_action is not None:
                confirm = f.get("confirm_duplicate_action", "")
                if confirm not in ("", "1"):
                    errors.append(
                        "The separate-work confirmation box was sent as "
                        f"'{confirm}'; only a ticked box confirms the "
                        "action is genuinely separate work. Nothing was "
                        "saved."
                    )
                elif confirm != "1":
                    errors.append(
                        "An identical open action already exists "
                        f"(action #{duplicate_action['id']}: same "
                        "title, site, owner and due date). Nothing "
                        "was saved. If this is genuinely separate "
                        "work, tick the confirmation and write why."
                    )
                elif not f.get("duplicate_action_reason", "").strip():
                    errors.append(
                        "A reason is required to convert a report "
                        "into a second identical action: write why it "
                        "is separate work."
                    )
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
            on=self.today_fn(),
        )
        store.audit(
            conn,
            "hazard_report",
            row["id"],
            "converted",
            f"{row['report_id']} -> action #{action_id}",
            on=self.today_fn(),
        )
        if duplicate_action is not None:
            store.audit(
                conn,
                "action",
                action_id,
                "separate action confirmed",
                f"Identical to open action "
                f"#{duplicate_action['id']}; converted as "
                "separate because: " + f["duplicate_action_reason"].strip(),
                on=self.today_fn(),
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
        reason = f.get("reason", "").strip()
        errors = self._hazard_errors(conn, values, with_id=False)
        if not reason:
            errors.append(
                "Reason for the correction is required — the "
                "history must say why the record changed."
            )
        if all(
            values[key] == str(row[key])
            for key in (
                "kind",
                "site_id",
                "reported_date",
                "reporter",
                "location",
                "description",
                "immediate_action",
            )
        ):
            errors.append(
                f"Report {row['report_id']} already stands with these "
                "values; a correction that changes nothing is not "
                "recorded. Nothing was saved."
            )
        action = None
        if row["action_id"]:
            action = conn.execute(
                "SELECT status, created_date, due_date, closed_date "
                "FROM actions WHERE id=?",
                (row["action_id"],),
            ).fetchone()
        moving_site = values["site_id"] != str(row["site_id"])
        if row["action_id"] and moving_site:
            if action is None or action["status"] != "withdrawn":
                errors.append(
                    "This report is converted to an action at its own site; "
                    "the report cannot move to another site away from it."
                )
            else:
                # The action is withdrawn, so the report is open
                # again with no live work at the recorded site: a
                # wrong-site typo is correctable, and the withdrawn
                # action is carried with the report below so
                # restoring it later stands at the report's site.
                # It is not carried onto a site whose life excludes
                # its due (or closure) date, where restoring it
                # could never stand.
                target = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (values["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    target,
                    str(action["closed_date"] or action["due_date"]),
                    "corrective action closure"
                    if action["closed_date"]
                    else "corrective action",
                )
                if problem:
                    errors.append(
                        f"Withdrawn action #{row['action_id']} would be "
                        f"carried with report {row['report_id']}: "
                        f"{problem} Nothing was saved."
                    )
        if row["action_id"] and self.valid_date(values["reported_date"]):
            created = action["created_date"] if action else ""
            if created and values["reported_date"] > created:
                errors.append(
                    f"Report {row['report_id']} was converted to action "
                    f"#{row['action_id']} on {created}; a reported date of "
                    f"{values['reported_date']} would put the report after "
                    "the action it created. Nothing was saved."
                )
            due = action["due_date"] if action else ""
            if due and values["reported_date"] > due:
                errors.append(
                    f"Report {row['report_id']} is converted to action "
                    f"#{row['action_id']} due {due}; a reported date of "
                    f"{values['reported_date']} would leave that action "
                    "due before the report that raised it. "
                    "Nothing was saved."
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
        if (
            row["action_id"]
            and moving_site
            and action is not None
            and action["status"] == "withdrawn"
        ):
            carried_site = conn.execute(
                "UPDATE actions SET site_id=? WHERE id=? AND status='withdrawn'",
                (values["site_id"], row["action_id"]),
            )
            if carried_site.rowcount:
                target = conn.execute(
                    "SELECT name FROM sites WHERE id=?", (values["site_id"],)
                ).fetchone()
                store.log_action(
                    conn,
                    int(row["action_id"]),
                    "site corrected",
                    f"Report {row['report_id']} corrected to "
                    f"{target['name'] if target else 'another site'}; "
                    f"its withdrawn action was carried with it; {reason}",
                    on=self.today_fn(),
                )
        if row["action_id"] and (
            values["kind"] != str(row["kind"])
            or values["description"] != str(row["description"])
        ):
            # Conversion copied the kind and description into the
            # action description the owner is chased with; carry a
            # correction of either into that copy, or the crew is
            # sent to the wrong work. An action description
            # deliberately rewritten since conversion no longer
            # stands as the exact copy and is untouched.
            old_copy = (
                f"From {KINDS[str(row['kind'])].lower()} report "
                f"{row['report_id']}: {row['description']}"
            )
            new_copy = (
                f"From {KINDS[values['kind']].lower()} report "
                f"{row['report_id']}: {values['description']}"
            )
            carried = conn.execute(
                "UPDATE actions SET description=? WHERE id=? AND description=?",
                (new_copy, row["action_id"], old_copy),
            )
            if carried.rowcount:
                store.log_action(
                    conn,
                    int(row["action_id"]),
                    "description corrected",
                    f"Report {row['report_id']} corrected: "
                    f"{old_copy} -> {new_copy}; {reason}",
                    on=self.today_fn(),
                )
        changes = "; ".join(
            f"{key} {row[key]!r} -> {values[key]!r}"
            for key in (
                "kind",
                "reported_date",
                "reporter",
                "location",
                "description",
                "immediate_action",
            )
            if str(row[key]) != values[key]
        )
        if values["site_id"] != str(row["site_id"]):
            changes = "; ".join(
                part
                for part in (
                    changes,
                    f"site_id {row['site_id']} -> {values['site_id']}",
                )
                if part
            )
        store.audit(
            conn,
            "hazard_report",
            row["id"],
            "corrected",
            f"{row['report_id']}: {reason}"
            + (f"; {changes}" if changes else "; no change"),
            on=self.today_fn(),
        )
        return self.redirect(f"/hazards/{row['id']}")
