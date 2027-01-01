"""Safety walk actions: close / reopen / correct / withdraw /
restore findings and walks, and the CSV export.  Split from
safety_walk.py by job; SafetyWalkMixin inherits this.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import cast

from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row
from .person_board_common import ReasonErrorsMixin
from .safety_finding_actions import (
    FINDING_KEYS,
    SafetyFindingActionsMixin,
    finding_status,
)

__all__ = [
    "FINDING_KEYS",
    "SafetyWalkActionsMixin",
    "closed_share",
    "finding_status",
]


def closed_share(findings: list[Row]) -> str:
    live = [f for f in findings if not f["withdrawn"]]
    if not live:
        return "undefined"
    closed = sum(1 for f in live if f["closed_date"])
    pct = (Decimal(closed) * 100 / Decimal(len(live))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"{pct}%"


class SafetyWalkActionsMixin(SafetyFindingActionsMixin, ReasonErrorsMixin):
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

    @staticmethod
    def _live_finding_clash(
        conn: Connection, walk: Row, location: str, description: str, exclude: object
    ) -> Row | None:
        # One finding, one identity: a case/spacing respelling of
        # the location and description is the same finding, never
        # a second live one counted twice.
        for row in conn.execute(
            "SELECT finding_id, location, description FROM safety_findings "
            "WHERE walk_id=? AND withdrawn=0 AND id<>?",
            (walk["id"], exclude),
        ):
            if identity_key(row["location"]) == identity_key(location) and identity_key(
                row["description"]
            ) == identity_key(description):
                return cast("Row", row)
        return None

    @staticmethod
    def _identical_live_walk(
        conn: Connection,
        site_id: object,
        walk_date: str,
        walked_by: str,
        area: str,
        notes: str,
        exclude_pk: object = 0,
        exclude_walk_id: str = "",
    ) -> Row | None:
        # The identical live walk under another id is the same
        # walk entered twice: it would double the live-walk
        # count. Create, correct and restore all pass here; a
        # withdrawn walk does not block re-recording.
        for other in conn.execute(
            "SELECT * FROM safety_walks WHERE site_id=? "
            "AND walk_date=? AND withdrawn=0 AND id<>? ORDER BY id",
            (site_id, walk_date, exclude_pk),
        ):
            if exclude_walk_id and identity_key(str(other["walk_id"])) == identity_key(
                exclude_walk_id
            ):
                continue
            if (
                identity_key(str(other["walked_by"])) == identity_key(walked_by)
                and identity_key(str(other["area"])) == identity_key(area)
                and identity_key(str(other["notes"] or "")) == identity_key(notes)
            ):
                return cast("Row", other)
        return None

    @staticmethod
    def _identical_walk_error(other: Row) -> str:
        return (
            f"This walk is already recorded as {other['walk_id']} "
            "with the same site, date, walked by, area and notes; "
            "the same walk is never recorded twice. Nothing was saved."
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
            clash = self._live_finding_clash(
                conn, walk, values["location"], values["description"], exclude
            )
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
        if self.valid_date(values["walk_date"]) and (
            values["walk_date"] != walk["walk_date"]
        ):
            # Same site-life rule as recording the walk: a
            # corrected date before the site opened (or after it
            # closed) back-fills a period the site was not in.
            # An edit leaving the date alone at a since-closed
            # site still records.
            problem = self.lifecycle_error(
                conn.execute(
                    "SELECT * FROM sites WHERE id=?", (walk["site_id"],)
                ).fetchone(),
                values["walk_date"],
                "safety walk",
            )
            if problem:
                errors.append(problem)
        if self.valid_date(values["walk_date"]):
            # Moving the walk later must not strand a live finding
            # due or closed before the walk that found it; adding
            # and closing already refuse those dates by name.
            for finding in self._walk_findings(conn, walk["id"]):
                if finding["withdrawn"]:
                    continue
                if finding["due_date"] < values["walk_date"]:
                    errors.append(
                        f"walk_date {values['walk_date']} is after "
                        f"finding {finding['finding_id']} due_date "
                        f"{finding['due_date']}; a finding cannot fall "
                        "due before the walk that found it. Nothing "
                        "was saved."
                    )
                if finding["closed_date"] and (
                    finding["closed_date"] < values["walk_date"]
                ):
                    errors.append(
                        f"walk_date {values['walk_date']} is after "
                        f"finding {finding['finding_id']} closed_date "
                        f"{finding['closed_date']}; a finding cannot be "
                        "closed before the walk that found it. Nothing "
                        "was saved."
                    )
        if (
            self.valid_date(values["walk_date"])
            and values["walked_by"]
            and values["area"]
        ):
            clash = self._identical_live_walk(
                conn,
                walk["site_id"],
                values["walk_date"],
                values["walked_by"],
                values["area"],
                values["notes"],
                exclude_pk=walk["id"],
            )
            if clash is not None:
                errors.append(self._identical_walk_error(clash))
        changes = [
            f"{k} {walk[k]} -> {values[k]}" for k in keys if str(walk[k]) != values[k]
        ]
        if not changes and not errors:
            errors.append(
                f"Walk {walk['walk_id']} already stands with walked_by "
                f"{values['walked_by']}, area {values['area']} on "
                f"{values['walk_date']}; nothing changed."
            )
        if errors:
            return self._walk_refusal(walk, errors)
        note = "; ".join(changes) + (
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
        # The withdrawal rides the correction history too, so a
        # restored walk does not read as never withdrawn.
        note = (
            f"withdrawn: {f['reason'].strip()} "
            f"({f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_walks SET withdrawn=1, withdraw_reason=?, "
            "correction_note=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                self._note(walk["correction_note"], note),
                walk["id"],
            ),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    def _walk_restore(self, conn: Connection, walk: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not walk["withdrawn"]:
            errors.append(f"Walk {walk['walk_id']} is not withdrawn.")
        else:
            clash = self._identical_live_walk(
                conn,
                walk["site_id"],
                str(walk["walk_date"]),
                str(walk["walked_by"]),
                str(walk["area"]),
                str(walk["notes"] or ""),
                exclude_pk=walk["id"],
            )
            if clash is not None:
                errors.append(self._identical_walk_error(clash))
            # Restoring brings the walk back live at its site, so
            # the same site-life rule as recording it applies: a
            # walk dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (walk["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(walk["walk_date"]), "safety walk")
            if problem:
                errors.append(problem)
            # Restoring the walk also revives its standing
            # findings, so each live closure binds to the site's
            # life like closing or restoring that finding does:
            # a closure dated after the site closed (the walk
            # withdrawn before closure, so closure was not
            # blocked) stays out with the walk. A withdrawn
            # finding binds nothing; its due date stays planned.
            for finding in self._walk_findings(conn, walk["id"]):
                if finding["withdrawn"] or not finding["closed_date"]:
                    continue
                problem = self.lifecycle_error(
                    site, str(finding["closed_date"]), "safety finding closure"
                )
                if problem:
                    errors.append(
                        f"Finding {finding['finding_id']} closed "
                        f"{finding['closed_date']}; {problem} The walk "
                        "stays withdrawn."
                    )
        if errors:
            return self._walk_refusal(walk, errors)
        note = (
            f"restored: {f['reason'].strip()} "
            f"({f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE safety_walks SET withdrawn=0, withdraw_reason='', "
            "correction_note=? WHERE id=?",
            (self._note(walk["correction_note"], note), walk["id"]),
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
        # Restoring a finding changes the walk's findings too: on a
        # withdrawn walk it would stand live the moment the walk is
        # restored, without being restored on a live walk.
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
        if form == "restore":
            return self._finding_restore(conn, walk, finding, f)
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
        if closed and self.valid_date(closed):
            # Closing a finding is work done at the walk's site,
            # so its closed_date binds to the site's life like the
            # walk date itself; the due date stays planned.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (walk["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, closed, "safety finding closure")
            if problem:
                errors.append(problem)
        if errors:
            return self._walk_refusal(walk, errors)
        conn.execute(
            "UPDATE safety_findings SET closed_by=?, closed_date=?, "
            "evidence=? WHERE id=?",
            (values["closed_by"], closed, values["evidence"], finding["id"]),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")

    # -- export -----------------------------------------------------------
