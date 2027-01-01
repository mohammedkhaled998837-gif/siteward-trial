"""Scaffold actions: inspect, withdraw/restore an inspection,
correct the interval, withdraw/restore the scaffold, and CSV
export. Split from scaffolds.py by job; ScaffoldsMixin
inherits this."""

import csv
import io
from datetime import date

from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .scaffolds_correct import ScaffoldsCorrectMixin
from .scaffolds_helpers import next_due as next_due
from .scaffolds_helpers import scaffold_future_error as scaffold_future_error
from .scaffolds_helpers import scaffold_status as scaffold_status
from .scaffolds_inspection import ScaffoldsInspectionMixin


class ScaffoldsActionsMixin(ScaffoldsInspectionMixin, ScaffoldsCorrectMixin):
    # ScaffoldsMixin provides these; declared for the checker.
    def _scaffold_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _scaffold_latest(self, conn: Connection, scaffold_pk: object) -> Row | None:
        raise NotImplementedError

    @staticmethod
    def _scaffold_interval_errors(value: str, erected_date: str) -> list[str]:
        raise NotImplementedError

    def _scaffold_refusal(self, scaffold: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _scaffold_duplicate_error(
        self,
        conn: Connection,
        *,
        site_id: int,
        location: str,
        description: str,
        erected_date: str,
        competent_person: str,
        interval_days: int,
        notes: str,
        exclude_id: int | None = None,
    ) -> str | None:
        # The identical live scaffold under a new tag is the same
        # scaffold entered twice: it would double the live and
        # never-inspected counts. A withdrawn scaffold does not
        # block re-recording it.
        for other in conn.execute(
            "SELECT * FROM scaffolds WHERE site_id=? "
            "AND erected_date=? AND withdrawn=0 ORDER BY id",
            (site_id, erected_date),
        ):
            if exclude_id is not None and int(other["id"]) == exclude_id:
                continue
            if int(other["inspection_interval_days"]) != interval_days:
                continue
            if all(
                identity_key(str(other[k] or "")) == identity_key(value)
                for k, value in (
                    ("location", location),
                    ("description", description),
                    ("competent_person", competent_person),
                    ("notes", notes),
                )
            ):
                return (
                    f"This scaffold is already recorded as "
                    f"{other['tag_id']} at {other['location']} "
                    f"erected {other['erected_date']} by "
                    f"{other['competent_person']}; the same live "
                    "scaffold is never recorded twice. "
                    "Nothing was saved."
                )
        return None

    def _scaffold_row_duplicate_error(
        self,
        conn: Connection,
        scaffold: Row,
        *,
        location: str | None = None,
        description: str | None = None,
        competent_person: str | None = None,
        interval_days: int | None = None,
        erected_date: str | None = None,
        site_id: int | None = None,
    ) -> str | None:
        return self._scaffold_duplicate_error(
            conn,
            site_id=site_id if site_id is not None else int(scaffold["site_id"]),
            location=location if location is not None else str(scaffold["location"]),
            description=(
                description
                if description is not None
                else str(scaffold["description"] or "")
            ),
            erected_date=(
                erected_date
                if erected_date is not None
                else str(scaffold["erected_date"])
            ),
            competent_person=(
                competent_person
                if competent_person is not None
                else str(scaffold["competent_person"])
            ),
            interval_days=(
                interval_days
                if interval_days is not None
                else int(scaffold["inspection_interval_days"])
            ),
            notes=str(scaffold["notes"] or ""),
            exclude_id=int(scaffold["id"]),
        )

    def _scaffold_action(self, conn: Connection, scaffold: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._scaffold_withdraw(conn, scaffold, f, form)
        if scaffold["withdrawn"]:
            return self._scaffold_refusal(
                scaffold,
                [
                    (
                        f"Scaffold {scaffold['tag_id']} is withdrawn; "
                        "restore it before recording anything on it."
                    )
                ],
            )
        if form == "inspect":
            return self._scaffold_inspect(conn, scaffold, f)
        if form in ("withdraw_inspection", "restore_inspection"):
            return self._scaffold_inspection_withdraw(conn, scaffold, f, form)
        if form == "correct_inspection":
            return self._scaffold_inspection_correct(conn, scaffold, f)
        if form == "correct":
            return self._scaffold_correct(conn, scaffold, f)
        if form == "correct_tag":
            return self._scaffold_correct_tag(conn, scaffold, f)
        if form == "correct_competent":
            return self._scaffold_correct_competent(conn, scaffold, f)
        if form == "correct_location":
            return self._scaffold_correct_location(conn, scaffold, f)
        if form == "correct_description":
            return self._scaffold_correct_description(conn, scaffold, f)
        if form == "correct_erected":
            return self._scaffold_correct_erected(conn, scaffold, f)
        if form == "correct_site":
            return self._scaffold_correct_site(conn, scaffold, f)
        return self._scaffold_refusal(scaffold, [f"Unknown form '{form}'."])

    def _scaffold_withdraw(
        self, conn: Connection, scaffold: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        if form == "withdraw" and scaffold["withdrawn"]:
            errors.append(f"Scaffold {scaffold['tag_id']} is already withdrawn.")
        if form == "restore" and not scaffold["withdrawn"]:
            errors.append(
                f"Scaffold {scaffold['tag_id']} is not withdrawn; "
                "there is nothing to restore."
            )
        if form == "restore" and scaffold["withdrawn"] and not errors:
            duplicate = self._scaffold_row_duplicate_error(conn, scaffold)
            if duplicate:
                errors.append(duplicate)
            # Restoring brings the scaffold back live at its
            # site, so the same site-life rule as recording it
            # applies: one erected after the site closed
            # (withdrawn before closure, so closure was not
            # blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (scaffold["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(scaffold["erected_date"]), "scaffold"
            )
            if problem:
                errors.append(problem)
            # Restoring the scaffold also revives its standing
            # inspections, so each binds to the site's life
            # like recording or restoring that inspection: one
            # dated after the site closed (scaffold withdrawn
            # before closure, so closure was not blocked)
            # stays out with the scaffold.
            for inspection in conn.execute(
                "SELECT inspected_date FROM scaffold_inspections "
                "WHERE scaffold_pk=? AND withdrawn=0 "
                "ORDER BY inspected_date",
                (scaffold["id"],),
            ):
                problem = self.lifecycle_error(
                    site,
                    str(inspection["inspected_date"]),
                    "scaffold inspection",
                )
                if problem:
                    errors.append(problem)
                    break
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        # The event stays in the correction history: restoring
        # clears the standing withdraw reason, never the record
        # of why and by whom it was withdrawn and restored.
        verb = "Withdrawn" if form == "withdraw" else "Restored"
        entry = f"{verb} on {event_date} by {actor}: {reason}"
        note = (
            f"{scaffold['correction_note']}; {entry}"
            if scaffold["correction_note"]
            else entry
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE scaffolds SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", note, scaffold["id"]),
            )
        else:
            conn.execute(
                "UPDATE scaffolds SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, scaffold["id"]),
            )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    # -- export ---------------------------------------------------------
    def scaffolds_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "tag_id",
                "site",
                "location",
                "description",
                "erected_date",
                "competent_person",
                "inspection_interval_days",
                "last_inspection_date",
                "last_result",
                "next_inspection_due",
                "status",
                "overdue_days",
                "notes",
                "correction_note",
            ]
        )
        for r in self._scaffold_rows(conn):
            latest = self._scaffold_latest(conn, r["id"])
            status = scaffold_status(r, latest, today)
            due = next_due(r, latest)
            overdue_days = ""
            if status == "overdue":
                overdue_days = str(
                    (date.fromisoformat(today) - date.fromisoformat(due)).days
                )
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["tag_id"],
                        r["site_name"] or "",
                        r["location"],
                        r["description"],
                        r["erected_date"],
                        r["competent_person"],
                        r["inspection_interval_days"],
                        latest["inspected_date"] if latest else "",
                        latest["result"] if latest else "",
                        due,
                        status,
                        overdue_days,
                        r["notes"],
                        r["correction_note"],
                    )
                ]
            )
        return self.download("scaffolds.csv", out.getvalue())
