"""Safety walk actions: close / reopen / correct / withdraw /
restore findings and walks, and the CSV export.  Split from
safety_walk.py by job; SafetyWalkMixin inherits this.
"""

import csv
import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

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


def closed_share(findings: list[Row]) -> str:
    live = [f for f in findings if not f["withdrawn"]]
    if not live:
        return "undefined"
    closed = sum(1 for f in live if f["closed_date"])
    pct = (Decimal(closed) * 100 / Decimal(len(live))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"{pct}%"


class SafetyWalkActionsMixin(ReasonErrorsMixin):
    # SafetyWalkMixin provides these; declared for the checker.
    def _walk(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _walk_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _walk_findings(self, conn: Connection, walk_pk: object) -> list[Row]:
        raise NotImplementedError

    def _walk_future_error(self, field: str, value: str) -> list[str]:
        # A walk and a finding closure happened, so a date typed
        # after today (one day late is the usual typo) is refused
        # naming the date and today. Due dates are planned and
        # stay free.
        today = self.today_fn().isoformat()
        if self.valid_date(value) and value > today:
            return [
                (
                    f"{field} {value} is after today ({today}); "
                    "it records something that happened, so it "
                    "cannot be dated in the future. Nothing was saved."
                )
            ]
        return []

    def _walk_refusal(self, walk: Row, errors: list[str]) -> Response:
        return self.html(
            "Safety walk",
            self.errors_block(errors)
            + f"<p><a href='/safety-walk/{walk['id']}'>Back to walk</a></p>",
        )

    def _finding_errors(
        self, conn: Connection, walk: Row, values: dict[str, str], exclude: object
    ) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in FINDING_KEYS
            if not values[k]
        ]
        due = values["due_date"]
        if due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        elif due and due < walk["walk_date"]:
            errors.append(
                f"due_date {due} is before the walk date "
                f"{walk['walk_date']}; a finding cannot fall due "
                "before the walk that found it."
            )
        if values["location"] and values["description"]:
            clash = conn.execute(
                "SELECT finding_id FROM safety_findings WHERE walk_id=? "
                "AND lower(location)=lower(?) AND lower(description)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (walk["id"], values["location"], values["description"], exclude),
            ).fetchone()
            if clash is not None:
                errors.append(
                    f"{values['description']} at {values['location']} is "
                    f"already on this walk as {clash['finding_id']}; "
                    "one finding is not recorded twice."
                )
        return errors

    # -- walk correct / withdraw / restore ------------------------------
    def _walk_correct(self, conn: Connection, walk: Row, f: Fields) -> Response:
        keys = ("walk_date", "walked_by", "area", "notes")
        values = {k: f.get(k, "").strip() for k in keys}
        errors = self._reason_errors(f)
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("walk_date", "walked_by", "area")
            if not values[k]
        ]
        if values["walk_date"] and not self.valid_date(values["walk_date"]):
            errors.append(
                f"walk_date '{values['walk_date']}' is not a valid YYYY-MM-DD date."
            )
        errors += self._walk_future_error("walk_date", values["walk_date"])
        if errors:
            return self._walk_refusal(walk, errors)
        changes = [
            f"{k} {walk[k]} -> {values[k]}" for k in keys if str(walk[k]) != values[k]
        ]
        note = ("; ".join(changes) if changes else "no change") + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_walks SET walk_date=?, walked_by=?, area=?, "
            "notes=?, correction_note=? WHERE id=?",
            (
                values["walk_date"],
                values["walked_by"],
                values["area"],
                values["notes"],
                self._note(walk["correction_note"], note),
                walk["id"],
            ),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def _walk_withdraw(self, conn: Connection, walk: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if walk["withdrawn"]:
            errors.append(f"Walk {walk['walk_id']} is already withdrawn.")
        if errors:
            return self._walk_refusal(walk, errors)
        conn.execute(
            "UPDATE safety_walks SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                walk["id"],
            ),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def _walk_restore(self, conn: Connection, walk: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not walk["withdrawn"]:
            errors.append(f"Walk {walk['walk_id']} is not withdrawn.")
        if errors:
            return self._walk_refusal(walk, errors)
        conn.execute(
            "UPDATE safety_walks SET withdrawn=0, withdraw_reason='' WHERE id=?",
            (walk["id"],),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    # -- finding close / reopen / correct / withdraw / restore ----------
    def safety_finding_action(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        walk_pk: str,
        finding_pk: str,
    ) -> Response:
        walk = self._walk(conn, walk_pk)
        if walk is None:
            return self.html("Safety walk", "<h1>Not found</h1>", "404 Not Found")
        finding = conn.execute(
            "SELECT * FROM safety_findings WHERE id=? AND walk_id=?",
            (finding_pk, walk_pk),
        ).fetchone()
        if finding is None:
            return self.html("Safety finding", "<h1>Not found</h1>", "404 Not Found")
        if method != "POST":
            return self.redirect(f"/safety-walk/{walk['id']}")
        form = f.get("form", "")
        if form == "restore":
            return self._finding_restore(conn, walk, finding, f)
        if walk["withdrawn"]:
            return self._walk_refusal(
                walk,
                [
                    (
                        f"Walk {walk['walk_id']} is withdrawn "
                        f"({walk['withdraw_reason']}); restore it before "
                        "changing its findings."
                    )
                ],
            )
        if finding["withdrawn"]:
            return self._walk_refusal(
                walk,
                [
                    (
                        f"Finding {finding['finding_id']} is withdrawn "
                        f"({finding['withdraw_reason']}); restore it "
                        "before changing it again."
                    )
                ],
            )
        if form == "close":
            return self._finding_close(conn, walk, finding, f)
        if form == "reopen":
            return self._finding_reopen(conn, walk, finding, f)
        if form == "correct":
            return self._finding_correct(conn, walk, finding, f)
        if form == "withdraw":
            return self._finding_withdraw(conn, walk, finding, f)
        return self._walk_refusal(walk, [f"Unknown form '{form}'."])

    def _finding_close(
        self, conn: Connection, walk: Row, finding: Row, f: Fields
    ) -> Response:
        values = {
            k: f.get(k, "").strip() for k in ("closed_by", "closed_date", "evidence")
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in values.items()
            if not v
        ]
        if finding["closed_date"]:
            errors.append(
                f"Finding {finding['finding_id']} is already closed "
                f"({finding['closed_date']} by {finding['closed_by']})."
            )
        closed = values["closed_date"]
        if closed and not self.valid_date(closed):
            errors.append(f"closed_date '{closed}' is not a valid YYYY-MM-DD date.")
        elif closed and closed < walk["walk_date"]:
            errors.append(
                f"closed_date {closed} is before the walk date "
                f"{walk['walk_date']}; a finding cannot be closed "
                "before the walk that found it."
            )
        errors += self._walk_future_error("closed_date", closed)
        if errors:
            return self._walk_refusal(walk, errors)
        conn.execute(
            "UPDATE safety_findings SET closed_by=?, closed_date=?, "
            "evidence=? WHERE id=?",
            (values["closed_by"], closed, values["evidence"], finding["id"]),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def _finding_reopen(
        self, conn: Connection, walk: Row, finding: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if not finding["closed_date"]:
            errors.append(f"Finding {finding['finding_id']} is not closed.")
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
        if errors:
            return self._walk_refusal(walk, errors)
        changes = [
            f"{k} {finding[k]} -> {values[k]}"
            for k in FINDING_KEYS
            if str(finding[k]) != values[k]
        ]
        note = ("; ".join(changes) if changes else "no change") + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_findings SET location=?, description=?, "
            "priority=?, owner=?, action_agreed=?, due_date=?, "
            "correction_note=? WHERE id=?",
            (
                values["location"],
                values["description"],
                values["priority"],
                values["owner"],
                values["action_agreed"],
                values["due_date"],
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
        conn.execute(
            "UPDATE safety_findings SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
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
            clash = conn.execute(
                "SELECT finding_id FROM safety_findings WHERE walk_id=? "
                "AND lower(location)=lower(?) AND lower(description)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (
                    walk["id"],
                    finding["location"],
                    finding["description"],
                    finding["id"],
                ),
            ).fetchone()
            if clash is not None:
                errors.append(
                    f"{finding['description']} at {finding['location']} is "
                    f"already on this walk as {clash['finding_id']}; "
                    "restoring this finding would record it twice."
                )
        if errors:
            return self._walk_refusal(walk, errors)
        conn.execute(
            "UPDATE safety_findings SET withdrawn=0, withdraw_reason='' WHERE id=?",
            (finding["id"],),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    # -- export -----------------------------------------------------------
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
                        )
                    ]
                )
        return self.download("safety-walk.csv", out.getvalue())

    def _finding_overdue_days(self, finding: Row) -> int:
        if finding["withdrawn"] or finding["closed_date"]:
            return 0
        due = date.fromisoformat(finding["due_date"])
        return max(0, (self.today_fn() - due).days)
