"""Safety walk finding reopen/correct/withdraw/restore and CSV.

Split from safety_walk_actions.py by job (direction-2340);
SafetyWalkActionsMixin inherits this. Move only."""

import csv
import io
from datetime import date

from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

FINDING_KEYS = (
    "location",
    "description",
    "priority",
    "owner",
    "action_agreed",
    "due_date",
)


def finding_status(finding: Row) -> str:
    if finding["withdrawn"]:
        return "withdrawn"
    return "closed" if finding["closed_date"] else "open"


class SafetyFindingActionsMixin(ReasonErrorsMixin):
    # SafetyWalkActionsMixin / SafetyWalkMixin provide these.
    def _walk_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _walk_findings(self, conn: Connection, walk_pk: object) -> list[Row]:
        raise NotImplementedError

    def _walk_refusal(self, walk: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    @staticmethod
    def _live_finding_clash(
        conn: Connection, walk: Row, location: str, description: str, exclude: object
    ) -> Row | None:
        raise NotImplementedError

    def _finding_errors(
        self, conn: Connection, walk: Row, values: dict[str, str], exclude: object
    ) -> list[str]:
        raise NotImplementedError

    def _finding_reopen(
        self, conn: Connection, walk: Row, finding: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if not finding["closed_date"]:
            errors.append(f"Finding {finding['finding_id']} is not closed.")
        event_date = f.get("event_date", "").strip()
        if self.valid_date(event_date):
            # Reopening puts the finding back open at the walk's
            # site on the entered day, and closing it again is
            # refused dated after closure: reopening dated after
            # the site closed would leave it open at a closed
            # site. Reopening on the closure day itself stands.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (walk["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, event_date, "safety finding reopening")
            if problem:
                errors.append(problem)
        if errors:
            return self._walk_refusal(walk, errors)
        note = (
            f"reopened: was closed {finding['closed_date']} by "
            f"{finding['closed_by']} ({finding['evidence']}) "
            f"({f['reason'].strip()}, {f['actor'].strip()}, "
            f"{f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_findings SET closed_by='', closed_date='', "
            "evidence='', correction_note=? WHERE id=?",
            (self._note(finding["correction_note"], note), finding["id"]),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def _finding_correct(
        self, conn: Connection, walk: Row, finding: Row, f: Fields
    ) -> Response:
        values = {k: f.get(k, "").strip() for k in FINDING_KEYS}
        errors = self._reason_errors(f)
        errors += self._finding_errors(conn, walk, values, finding["id"])
        # A closed finding's closer name can be corrected here too,
        # so a spelling typo never forces reopening a closed
        # finding; the closed date and evidence stand. An old form
        # without the field keeps the recorded name.
        closed_by = str(finding["closed_by"])
        if finding["closed_date"] and "closed_by" in f:
            closed_by = f.get("closed_by", "").strip()
            if not closed_by:
                errors.append(
                    "closed_by is empty; enter it — it is never filled in for you."
                )
        changes = [
            f"{k} {finding[k]} -> {values[k]}"
            for k in FINDING_KEYS
            if str(finding[k]) != values[k]
        ]
        if closed_by != str(finding["closed_by"]):
            changes.append(f"closed_by {finding['closed_by']} -> {closed_by}")
        if not changes and not errors:
            errors.append(
                f"Finding {finding['finding_id']} already stands with "
                f"owner {values['owner']} due {values['due_date']}; "
                "nothing changed."
            )
        if errors:
            return self._walk_refusal(walk, errors)
        note = "; ".join(changes) + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_findings SET location=?, description=?, "
            "priority=?, owner=?, action_agreed=?, due_date=?, "
            "closed_by=?, correction_note=? WHERE id=?",
            (
                values["location"],
                values["description"],
                values["priority"],
                values["owner"],
                values["action_agreed"],
                values["due_date"],
                closed_by,
                self._note(finding["correction_note"], note),
                finding["id"],
            ),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def _finding_withdraw(
        self, conn: Connection, walk: Row, finding: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._walk_refusal(walk, errors)
        note = (
            f"withdrawn: {f['reason'].strip()} "
            f"({f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_findings SET withdrawn=1, withdraw_reason=?, "
            "correction_note=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                self._note(finding["correction_note"], note),
                finding["id"],
            ),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def _finding_restore(
        self, conn: Connection, walk: Row, finding: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if not finding["withdrawn"]:
            errors.append(f"Finding {finding['finding_id']} is not withdrawn.")
        else:
            clash = self._live_finding_clash(
                conn,
                walk,
                finding["location"],
                finding["description"],
                finding["id"],
            )
            if clash is not None:
                errors.append(
                    f"{finding['description']} at {finding['location']} is "
                    f"already on this walk as {clash['finding_id']}; "
                    "restoring this finding would record it twice."
                )
            # The walk date may have been corrected later while
            # this finding stood withdrawn (that correction checks
            # live findings only). Restoring must not revive a
            # finding due or closed before the walk that found
            # it, the state add, close and walk-correct refuse.
            if finding["due_date"] < walk["walk_date"]:
                errors.append(
                    f"Finding {finding['finding_id']} due_date "
                    f"{finding['due_date']} is before the walk date "
                    f"{walk['walk_date']}; a finding cannot fall due "
                    "before the walk that found it, so it stays "
                    "withdrawn. Correct the walk date back first."
                )
            if finding["closed_date"] and (finding["closed_date"] < walk["walk_date"]):
                errors.append(
                    f"Finding {finding['finding_id']} closed_date "
                    f"{finding['closed_date']} is before the walk date "
                    f"{walk['walk_date']}; a finding cannot be closed "
                    "before the walk that found it, so it stays "
                    "withdrawn. Correct the walk date back first."
                )
            if finding["closed_date"]:
                # The site may have closed before this closure
                # while the finding stood withdrawn (that closure
                # checks live findings only). Restoring must not
                # revive a closure dated outside the site's life,
                # the state the close door refuses.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (walk["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, str(finding["closed_date"]), "safety finding closure"
                )
                if problem:
                    errors.append(problem)
        if errors:
            return self._walk_refusal(walk, errors)
        note = (
            f"restored: {f['reason'].strip()} "
            f"({f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_findings SET withdrawn=0, withdraw_reason='', "
            "correction_note=? WHERE id=?",
            (self._note(finding["correction_note"], note), finding["id"]),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def safety_walk_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "walk_id",
                "site",
                "walk_date",
                "walked_by",
                "area",
                "walk_status",
                "finding_id",
                "location",
                "description",
                "priority",
                "owner",
                "action_agreed",
                "due_date",
                "status",
                "closed_by",
                "closed_date",
                "evidence",
                "walk_correction_note",
                "history",
            ]
        )
        for walk in reversed(self._walk_rows(conn)):
            findings = self._walk_findings(conn, walk["id"])
            if not findings:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in (
                            walk["walk_id"],
                            walk["site_name"],
                            walk["walk_date"],
                            walk["walked_by"],
                            walk["area"],
                            "withdrawn" if walk["withdrawn"] else "live",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            walk["correction_note"],
                            "",
                        )
                    ]
                )
            for finding in findings:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in (
                            walk["walk_id"],
                            walk["site_name"],
                            walk["walk_date"],
                            walk["walked_by"],
                            walk["area"],
                            "withdrawn" if walk["withdrawn"] else "live",
                            finding["finding_id"],
                            finding["location"],
                            finding["description"],
                            finding["priority"],
                            finding["owner"],
                            finding["action_agreed"],
                            finding["due_date"],
                            finding_status(finding),
                            finding["closed_by"],
                            finding["closed_date"],
                            finding["evidence"],
                            walk["correction_note"],
                            finding["correction_note"],
                        )
                    ]
                )
        return self.download("safety-walk.csv", out.getvalue())

    def _finding_overdue_days(self, finding: Row) -> int:
        if finding["withdrawn"] or finding["closed_date"]:
            return 0
        due = date.fromisoformat(finding["due_date"])
        return max(0, (self.today_fn() - due).days)
