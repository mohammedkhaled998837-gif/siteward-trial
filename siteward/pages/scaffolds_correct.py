"""Scaffold correction actions, split from scaffolds_actions.py
by job; ScaffoldsActionsMixin inherits this."""

from ..importing_common import identity_key
from .common import Connection, Fields, PageMixin, Response, Row, recorded_site
from .scaffolds_helpers import scaffold_future_error


class ScaffoldsCorrectMixin(PageMixin):
    # ScaffoldsActionsMixin provides this; declared for the checker.
    def _scaffold_refusal(self, scaffold: Row, errors: list[str]) -> Response:
        raise NotImplementedError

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
        raise NotImplementedError

    @staticmethod
    def _scaffold_interval_errors(value: str, erected_date: str) -> list[str]:
        raise NotImplementedError

    def _scaffold_correct(self, conn: Connection, scaffold: Row, f: Fields) -> Response:
        value = f.get("inspection_interval_days", "").strip()
        errors = self._scaffold_interval_errors(value, scaffold["erected_date"])
        if (
            not errors
            and int(value.lstrip("0") or "0") == scaffold["inspection_interval_days"]
        ):
            errors.append(
                f"Scaffold {scaffold['tag_id']} already stands with an "
                f"inspection interval of {scaffold['inspection_interval_days']} "
                "days; nothing was changed."
            )
        if not errors:
            duplicate = self._scaffold_row_duplicate_error(
                conn, scaffold, interval_days=int(value.lstrip("0"))
            )
            if duplicate:
                errors.append(duplicate)
        reason, actor, event_date, errors = self._withdraw_fields(f, errors)
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        note = (
            f"inspection_interval_days "
            f"{scaffold['inspection_interval_days']} -> {int(value.lstrip('0'))} "
            f"on {event_date} by {actor}: {reason}"
        )
        if scaffold["correction_note"]:
            note = f"{scaffold['correction_note']}; {note}"
        conn.execute(
            "UPDATE scaffolds SET inspection_interval_days=?, "
            "correction_note=? WHERE id=?",
            (int(value.lstrip("0")), note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_correct_tag(
        self, conn: Connection, scaffold: Row, f: Fields
    ) -> Response:
        value = f.get("tag_id", "").strip()
        errors: list[str] = []
        if not value:
            errors.append(
                "tag_id is empty; enter the replacement tag — "
                "it is never filled in for you."
            )
        elif identity_key(value) == identity_key(str(scaffold["tag_id"])):
            errors.append(
                f"Tag {value} is already this scaffold's tag; nothing was changed."
            )
        else:
            # Compare by identity, not lower() alone, so a respelled
            # tag of another scaffold is the same tag and is never
            # recorded twice.
            for other in conn.execute(
                "SELECT tag_id FROM scaffolds WHERE id<>? ORDER BY id",
                (scaffold["id"],),
            ):
                if identity_key(str(other["tag_id"])) == identity_key(value):
                    errors.append(
                        f"Tag {value} is already recorded on another "
                        f"scaffold as {other['tag_id']}; the same tag "
                        "is not recorded twice."
                    )
                    break
        reason, actor, event_date, errors = self._withdraw_fields(f, errors)
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        note = (
            f"tag_id {scaffold['tag_id']} -> {value} "
            f"on {event_date} by {actor}: {reason}"
        )
        if scaffold["correction_note"]:
            note = f"{scaffold['correction_note']}; {note}"
        conn.execute(
            "UPDATE scaffolds SET tag_id=?, correction_note=? WHERE id=?",
            (value, note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_correct_competent(
        self, conn: Connection, scaffold: Row, f: Fields
    ) -> Response:
        return self._scaffold_correct_text(
            conn, scaffold, f, "competent_person", "competent person"
        )

    def _scaffold_correct_location(
        self, conn: Connection, scaffold: Row, f: Fields
    ) -> Response:
        return self._scaffold_correct_text(conn, scaffold, f, "location", "location")

    def _scaffold_correct_description(
        self, conn: Connection, scaffold: Row, f: Fields
    ) -> Response:
        return self._scaffold_correct_text(
            conn, scaffold, f, "description", "description"
        )

    def _scaffold_correct_erected(
        self, conn: Connection, scaffold: Row, f: Fields
    ) -> Response:
        """Fix a mistyped erected date from the scaffold screen.

        The erected date drives next due before the first
        inspection and refuses inspections dated before it, so
        the corrected date stays inside the site's life, is not
        in the future, and is not after the earliest standing
        inspection; old -> new stays named with the reason.
        """
        value = f.get("erected_date", "").strip()
        errors: list[str] = []
        if not value:
            errors.append(
                "erected_date is empty; enter the corrected "
                "erected date — it is never filled in for you."
            )
        elif not self.valid_date(value):
            errors.append(f"erected_date '{value}' is not a valid YYYY-MM-DD date.")
        elif value == scaffold["erected_date"]:
            errors.append(
                f"Scaffold {scaffold['tag_id']} already stands with an "
                f"erected date of {value}; nothing was changed."
            )
        else:
            future = scaffold_future_error(
                "erected_date", value, self.today_fn().isoformat()
            )
            if future:
                errors.append(future)
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (scaffold["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, value, "scaffold")
            if problem:
                errors.append(problem)
            earliest = conn.execute(
                "SELECT MIN(inspected_date) FROM scaffold_inspections "
                "WHERE scaffold_pk=? AND withdrawn=0",
                (scaffold["id"],),
            ).fetchone()[0]
            if earliest is not None and value > str(earliest):
                errors.append(
                    f"erected_date {value} is after the standing "
                    f"inspection {earliest}; a scaffold cannot be "
                    "erected after it was inspected. Nothing was saved."
                )
            errors.extend(
                self._scaffold_interval_errors(
                    str(scaffold["inspection_interval_days"]), value
                )
            )
            if not errors:
                duplicate = self._scaffold_row_duplicate_error(
                    conn, scaffold, erected_date=value
                )
                if duplicate:
                    errors.append(duplicate)
        reason, actor, event_date, errors = self._withdraw_fields(f, errors)
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        note = (
            f"erected_date {scaffold['erected_date']} -> {value} "
            f"on {event_date} by {actor}: {reason}"
        )
        if scaffold["correction_note"]:
            note = f"{scaffold['correction_note']}; {note}"
        conn.execute(
            "UPDATE scaffolds SET erected_date=?, correction_note=? WHERE id=?",
            (value, note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_correct_site(
        self, conn: Connection, scaffold: Row, f: Fields
    ) -> Response:
        """Fix a scaffold recorded against the wrong site.

        Only the site moves: erected date, inspections, interval
        and due date stand, so the corrected site's life must
        cover the erected date and every standing inspection,
        the same rule as recording each of them there; old -> new
        site names stay named with the reason.
        """
        value = f.get("site_id", "").strip()
        errors: list[str] = []
        site = None
        if not value:
            errors.append(
                "site_id is empty; choose the site this scaffold "
                "stands at — it is never filled in for you."
            )
        else:
            site, problem = recorded_site(conn, value)
            if problem:
                errors.append(problem)
        if site is not None:
            if int(site["id"]) == int(scaffold["site_id"]):
                errors.append(
                    f"Scaffold {scaffold['tag_id']} already stands at "
                    f"{site['name']}; site unchanged, nothing was changed."
                )
            else:
                problem = self.lifecycle_error(
                    site, str(scaffold["erected_date"]), "scaffold"
                )
                if problem:
                    errors.append(problem)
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
                if not errors:
                    duplicate = self._scaffold_row_duplicate_error(
                        conn, scaffold, site_id=int(site["id"])
                    )
                    if duplicate:
                        errors.append(duplicate)
        reason, actor, event_date, errors = self._withdraw_fields(f, errors)
        if errors or site is None:
            return self._scaffold_refusal(scaffold, errors)
        note = (
            f"site {scaffold['site_name']} -> {site['name']} "
            f"on {event_date} by {actor}: {reason}"
        )
        if scaffold["correction_note"]:
            note = f"{scaffold['correction_note']}; {note}"
        conn.execute(
            "UPDATE scaffolds SET site_id=?, correction_note=? WHERE id=?",
            (int(site["id"]), note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_correct_text(
        self, conn: Connection, scaffold: Row, f: Fields, field: str, label: str
    ) -> Response:
        """Fix a mistyped scaffold text field from its screen.

        Only the spelling moves: interval, due date, status and
        recorded inspections stand, and old -> new stays named
        with the reason in the correction note.
        """
        value = f.get(field, "").strip()
        errors: list[str] = []
        if not value:
            errors.append(
                f"{field} is empty; enter the corrected "
                f"{label} — it is never filled in for you."
            )
        elif value == scaffold[field]:
            errors.append(f"{field} {value} is unchanged; nothing was changed.")
        if not errors:
            duplicate = self._scaffold_row_duplicate_error(
                conn,
                scaffold,
                location=value if field == "location" else None,
                description=value if field == "description" else None,
                competent_person=value if field == "competent_person" else None,
            )
            if duplicate:
                errors.append(duplicate)
        reason, actor, event_date, errors = self._withdraw_fields(f, errors)
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        note = (
            f"{field} {scaffold[field]} -> {value} on {event_date} by {actor}: {reason}"
        )
        if scaffold["correction_note"]:
            note = f"{scaffold['correction_note']}; {note}"
        conn.execute(
            f"UPDATE scaffolds SET {field}=?, correction_note=? WHERE id=?",
            (value, note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")
