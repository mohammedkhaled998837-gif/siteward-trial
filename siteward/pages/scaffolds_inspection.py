"""Scaffold inspection actions, split from scaffolds_actions.py
by job; ScaffoldsActionsMixin inherits this."""

from typing import cast

from ..importing_common import identity_key
from .common import Connection, Fields, PageMixin, Response, Row
from .scaffolds_helpers import scaffold_future_error


class ScaffoldsInspectionMixin(PageMixin):
    # ScaffoldsActionsMixin provides this; declared for the checker.
    def _scaffold_refusal(self, scaffold: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    @staticmethod
    def _standing_scaffold_inspection(
        conn: Connection,
        scaffold_pk: object,
        inspected_date: str,
        competent_person: str,
        result: str,
        findings: str,
        exclude_id: int | None = None,
    ) -> Row | None:
        """The standing inspection this one repeats, if any.

        Person and findings compare by identity, so respelling
        either with extra spaces or different case is still the
        same inspection; a withdrawn inspection never blocks.
        """
        rows = conn.execute(
            "SELECT * FROM scaffold_inspections WHERE scaffold_pk=? "
            "AND inspected_date=? AND result=? AND withdrawn=0",
            (scaffold_pk, inspected_date, result),
        ).fetchall()
        for row in rows:
            if exclude_id is not None and int(row["id"]) == exclude_id:
                continue
            if identity_key(str(row["competent_person"])) == identity_key(
                competent_person
            ) and identity_key(str(row["findings"] or "")) == identity_key(findings):
                return cast(Row, row)
        return None

    @staticmethod
    def _scaffold_inspection_erected_error(
        scaffold: Row, inspected_date: str
    ) -> str | None:
        """Refusal when an inspection predates the scaffold.

        Recording and restoring share this door: a withdrawn
        inspection is invisible to an erected-date correction, so
        restoring it afterwards must not stand an inspection
        dated before the scaffold was erected. The erected day
        itself stands.
        """
        if inspected_date < str(scaffold["erected_date"]):
            return (
                f"inspected_date {inspected_date} is before "
                f"the erected date {scaffold['erected_date']}."
            )
        return None

    def _scaffold_inspect(self, conn: Connection, scaffold: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in ("inspected_date", "competent_person", "result", "findings")
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("inspected_date", "competent_person")
            if not values[k]
        ]
        if values["result"] not in ("pass", "fail"):
            errors.append(
                f"result '{values['result']}' is not pass or fail; "
                "choose the result the competent person recorded — "
                "none is preselected."
            )
        if values["result"] == "fail" and not values["findings"]:
            errors.append(
                "findings is empty; a failed inspection names what "
                "failed, so the scaffold stays do-not-use for a "
                "stated reason."
            )
        if values["inspected_date"] and not self.valid_date(values["inspected_date"]):
            errors.append(
                f"inspected_date '{values['inspected_date']}' is not "
                "a valid YYYY-MM-DD date."
            )
        elif values["inspected_date"] and (
            erected := self._scaffold_inspection_erected_error(
                scaffold, values["inspected_date"]
            )
        ):
            errors.append(erected)
        elif values["inspected_date"]:
            future = scaffold_future_error(
                "inspected_date",
                values["inspected_date"],
                self.today_fn().isoformat(),
            )
            if future:
                errors.append(future)
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (scaffold["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["inspected_date"], "scaffold inspection"
            )
            if problem:
                errors.append(problem)
        if values["inspected_date"] and values["competent_person"]:
            duplicate = self._standing_scaffold_inspection(
                conn,
                scaffold["id"],
                values["inspected_date"],
                values["competent_person"],
                values["result"],
                values["findings"],
            )
            if duplicate is not None:
                errors.append(
                    f"An inspection of {scaffold['tag_id']} on "
                    f"{values['inspected_date']} by "
                    f"{duplicate['competent_person']} is already "
                    "recorded; the same inspection is not recorded "
                    "twice."
                )
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        conn.execute(
            "INSERT INTO scaffold_inspections(scaffold_pk, "
            "inspected_date, competent_person, result, findings) "
            "VALUES(?,?,?,?,?)",
            (
                scaffold["id"],
                values["inspected_date"],
                values["competent_person"],
                values["result"],
                values["findings"],
            ),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_inspection_withdraw(
        self, conn: Connection, scaffold: Row, f: Fields, form: str
    ) -> Response:
        raw_id = f.get("inspection_id", "").strip()
        reason, actor, event_date, errors = self._withdraw_fields(f)
        inspection = None
        if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 18:
            errors.append(f"inspection_id '{raw_id}' is not a recorded inspection.")
        else:
            inspection = conn.execute(
                "SELECT * FROM scaffold_inspections WHERE id=? AND scaffold_pk=?",
                (int(raw_id), scaffold["id"]),
            ).fetchone()
            if inspection is None:
                errors.append(
                    f"inspection_id '{raw_id}' is not a recorded "
                    f"inspection of {scaffold['tag_id']}."
                )
        if inspection is not None:
            if form == "withdraw_inspection" and inspection["withdrawn"]:
                errors.append("That inspection is already withdrawn.")
            if form == "restore_inspection" and not inspection["withdrawn"]:
                errors.append("That inspection is not withdrawn; nothing to restore.")
            if form == "restore_inspection" and inspection["withdrawn"]:
                duplicate = self._standing_scaffold_inspection(
                    conn,
                    scaffold["id"],
                    inspection["inspected_date"],
                    inspection["competent_person"],
                    inspection["result"],
                    inspection["findings"],
                    exclude_id=int(inspection["id"]),
                )
                if duplicate is not None:
                    errors.append(
                        "A standing inspection by the same competent "
                        "person on the same date was recorded while "
                        "this one was withdrawn; restoring would "
                        "count the inspection twice."
                    )
                erected = self._scaffold_inspection_erected_error(
                    scaffold, str(inspection["inspected_date"])
                )
                if erected:
                    errors.append(
                        erected + " Correct the erected date first if it is "
                        "the typo; nothing was restored."
                    )
                # Restoring an inspection dated outside its
                # site's life would strand it there, the same
                # refusal as recording it on that date; the
                # site may have closed before the inspected
                # date while the inspection stood withdrawn.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (scaffold["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, str(inspection["inspected_date"]), "scaffold inspection"
                )
                if problem:
                    errors.append(problem)
        if errors or inspection is None:
            return self._scaffold_refusal(scaffold, errors)
        # The event stays in the scaffold correction history:
        # restoring clears the standing withdraw reason, never the
        # record of why and by whom the inspection was withdrawn
        # and restored.
        verb = "withdrawn" if form == "withdraw_inspection" else "restored"
        entry = (
            f"inspection {inspection['inspected_date']} {verb} "
            f"on {event_date} by {actor}: {reason}"
        )
        note = (
            f"{scaffold['correction_note']}; {entry}"
            if scaffold["correction_note"]
            else entry
        )
        if form == "withdraw_inspection":
            conn.execute(
                "UPDATE scaffold_inspections SET withdrawn=1, "
                "withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", inspection["id"]),
            )
        else:
            conn.execute(
                "UPDATE scaffold_inspections SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (inspection["id"],),
            )
        conn.execute(
            "UPDATE scaffolds SET correction_note=? WHERE id=?",
            (note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_inspection_correct(
        self, conn: Connection, scaffold: Row, f: Fields
    ) -> Response:
        """Fix a mistyped inspection in place.

        A fail typed as pass otherwise leaves the scaffold in
        service, and a date typed late hides an overdue scaffold
        behind a later due date; correcting result, findings,
        inspected date or competent person flips the standing
        status and due date with it, old -> new named with the
        reason. Absent date/person fields keep the recorded
        values. A withdrawn inspection is restored first, never
        corrected unseen.
        """
        raw_id = f.get("inspection_id", "").strip()
        result = f.get("result", "").strip()
        findings = f.get("findings", "").strip()
        new_date = (
            f.get("inspected_date", "").strip() if "inspected_date" in f else None
        )
        new_person = (
            f.get("competent_person", "").strip() if "competent_person" in f else None
        )
        errors: list[str] = []
        inspection = None
        if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 18:
            errors.append(f"inspection_id '{raw_id}' is not a recorded inspection.")
        else:
            inspection = conn.execute(
                "SELECT * FROM scaffold_inspections WHERE id=? AND scaffold_pk=?",
                (int(raw_id), scaffold["id"]),
            ).fetchone()
            if inspection is None:
                errors.append(
                    f"inspection_id '{raw_id}' is not a recorded "
                    f"inspection of {scaffold['tag_id']}."
                )
        if result not in ("pass", "fail"):
            errors.append(
                f"result '{result}' is not pass or fail; choose the "
                "result the competent person recorded — none is "
                "preselected."
            )
        if result == "fail" and not findings:
            errors.append(
                "findings is empty; a failed inspection names what "
                "failed, so the scaffold stays do-not-use for a "
                "stated reason."
            )
        if inspection is not None:
            if inspection["withdrawn"]:
                errors.append(
                    "That inspection is withdrawn; restore it before "
                    "correcting it, so the correction is made on a "
                    "standing inspection."
                )
            else:
                eff_date = (
                    new_date
                    if new_date is not None
                    else str(inspection["inspected_date"])
                )
                eff_person = (
                    new_person
                    if new_person is not None
                    else str(inspection["competent_person"])
                )
                if new_person is not None and not new_person:
                    errors.append(
                        "competent_person is empty; enter the competent "
                        "person who made the inspection — it is never "
                        "filled in for you."
                    )
                if new_date is not None:
                    if not new_date:
                        errors.append(
                            "inspected_date is empty; enter the corrected "
                            "inspected date — it is never filled in for you."
                        )
                    elif not self.valid_date(new_date):
                        errors.append(
                            f"inspected_date '{new_date}' is not a valid "
                            "YYYY-MM-DD date."
                        )
                    elif new_date < scaffold["erected_date"]:
                        errors.append(
                            f"inspected_date {new_date} is before the "
                            f"erected date {scaffold['erected_date']}."
                        )
                    else:
                        future = scaffold_future_error(
                            "inspected_date",
                            new_date,
                            self.today_fn().isoformat(),
                        )
                        if future:
                            errors.append(future)
                        site = conn.execute(
                            "SELECT * FROM sites WHERE id=?", (scaffold["site_id"],)
                        ).fetchone()
                        problem = self.lifecycle_error(
                            site, new_date, "scaffold inspection"
                        )
                        if problem:
                            errors.append(problem)
                if (
                    not errors
                    and eff_date == str(inspection["inspected_date"])
                    and eff_person == str(inspection["competent_person"])
                    and result == inspection["result"]
                    and findings == str(inspection["findings"] or "")
                ):
                    errors.append(
                        f"Inspection {inspection['inspected_date']} already "
                        f"stands as {result} with those findings; "
                        "nothing was changed."
                    )
                elif not errors and result in ("pass", "fail"):
                    duplicate = self._standing_scaffold_inspection(
                        conn,
                        scaffold["id"],
                        eff_date,
                        eff_person,
                        result,
                        findings,
                        exclude_id=int(inspection["id"]),
                    )
                    if duplicate is not None:
                        errors.append(
                            "A standing inspection by the same competent "
                            "person on the same date already stands with "
                            "that result and findings; correcting onto "
                            "it would count the inspection twice."
                        )
        reason, actor, event_date, errors = self._withdraw_fields(f, errors)
        if errors or inspection is None:
            return self._scaffold_refusal(scaffold, errors)
        eff_date = (
            new_date if new_date is not None else str(inspection["inspected_date"])
        )
        eff_person = (
            new_person
            if new_person is not None
            else str(inspection["competent_person"])
        )
        entry = (
            f"inspection {inspection['inspected_date']} -> {eff_date}, "
            f"competent person {inspection['competent_person']} -> "
            f"{eff_person}, result {inspection['result']} -> {result}, "
            f"findings '{inspection['findings']}' -> '{findings}' "
            f"on {event_date} by {actor}: {reason}"
        )
        note = (
            f"{scaffold['correction_note']}; {entry}"
            if scaffold["correction_note"]
            else entry
        )
        conn.execute(
            "UPDATE scaffold_inspections SET inspected_date=?, "
            "competent_person=?, result=?, findings=? WHERE id=?",
            (eff_date, eff_person, result, findings, inspection["id"]),
        )
        conn.execute(
            "UPDATE scaffolds SET correction_note=? WHERE id=?",
            (note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")
