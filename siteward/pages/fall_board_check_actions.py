"""Fall board withdraw/check/CSV actions, split from
fall_board_actions.py by job; FallBoardActionsMixin inherits
this, combined class unchanged.
"""

import csv
import io
from typing import TYPE_CHECKING

from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

CHECK_FIELDS = ("checked_date", "checked_by", "result", "findings")


class FallBoardCheckActionsMixin(ReasonErrorsMixin):
    if TYPE_CHECKING:
        # Provided by FallBoardActionsMixin in the combined class.
        def _fall_board_rows(
            self, conn: Connection
        ) -> list[tuple[Row, Row | None, str, str, int | None]]: ...

        def _fall_check_value_errors(
            self, conn: Connection, area: Row, values: dict[str, str]
        ) -> list[str]: ...

        @staticmethod
        def _fall_check_values(f: Fields) -> dict[str, str]: ...

        def _fall_duplicate_check_errors(
            self,
            conn: Connection,
            area: Row,
            values: dict[str, str],
            exclude_pk: object = None,
        ) -> list[str]: ...

        def _fall_duplicate_location_errors(
            self,
            conn: Connection,
            site_id: object,
            location: str,
            exclude_pk: object = None,
        ) -> list[str]: ...

        @staticmethod
        def _fall_note(old: str, addition: str) -> str: ...

        def _fall_refusal(self, area: Row, errors: list[str]) -> Response: ...

    def _fall_area_withdraw(
        self, conn: Connection, area: Row, f: Fields, form: str
    ) -> Response:
        errors = self._reason_errors(f)
        if form == "withdraw" and area["withdrawn"]:
            errors.append("this area is already withdrawn.")
        if form == "restore" and not area["withdrawn"]:
            errors.append("this area is not withdrawn.")
        if form == "restore" and area["withdrawn"]:
            # The site may have closed before the area opened
            # while it was withdrawn; restoring would revive an
            # area opened outside the site's life.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (area["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(area["opened_date"]), "fall-protection area"
            )
            if problem:
                errors.append(problem)
            errors += self._fall_duplicate_location_errors(
                conn, area["site_id"], str(area["location"]), area["id"]
            )
            # Restoring the area also revives its standing
            # checks, so each binds to the site's life like
            # recording or restoring that check: a check dated
            # after the site closed (area withdrawn before
            # closure, so closure was not blocked) stays out
            # with the area. A withdrawn check binds nothing.
            for check in conn.execute(
                "SELECT checked_date FROM fall_area_checks "
                "WHERE area_pk=? AND withdrawn=0 ORDER BY checked_date",
                (area["id"],),
            ):
                problem = self.lifecycle_error(
                    site, str(check["checked_date"]), "fall check"
                )
                if problem:
                    errors.append(problem)
                    break
        if errors:
            return self._fall_refusal(area, errors)
        note = self._fall_note(
            area["correction_note"],
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by {f['actor'].strip()}: "
            f"{f['reason'].strip()}",
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE fall_areas SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f["reason"].strip(), note, area["id"]),
            )
        else:
            conn.execute(
                "UPDATE fall_areas SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, area["id"]),
            )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    def _fall_check_action(
        self, conn: Connection, area: Row, f: Fields, form: str
    ) -> Response:
        check_pk = f.get("check_pk", "").strip()
        check = None
        if check_pk.isdigit():
            check = conn.execute(
                "SELECT * FROM fall_area_checks WHERE id=? AND area_pk=?",
                (check_pk, area["id"]),
            ).fetchone()
        if check is None:
            return self._fall_refusal(area, ["that check is not on this area."])
        if form == "check_correct":
            return self._fall_check_correct(conn, area, check, f)
        errors = self._reason_errors(f)
        if form == "check_withdraw" and check["withdrawn"]:
            errors.append("this check is already withdrawn.")
        if form == "check_restore" and not check["withdrawn"]:
            errors.append("this check is not withdrawn.")
        if form == "check_restore" and check["withdrawn"]:
            # Same site-life rule as recording the check: a check
            # dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (area["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(check["checked_date"]), "fall check"
            )
            if problem:
                errors.append(problem)
            standing = {k: str(check[k] or "") for k in CHECK_FIELDS}
            errors += self._fall_duplicate_check_errors(
                conn, area, standing, check["id"]
            )
        if errors:
            return self._fall_refusal(area, errors)
        note = self._fall_note(
            check["correction_note"],
            f"{'Withdrawn' if form == 'check_withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by {f['actor'].strip()}: "
            f"{f['reason'].strip()}",
        )
        if form == "check_withdraw":
            conn.execute(
                "UPDATE fall_area_checks SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (f["reason"].strip(), note, check["id"]),
            )
        else:
            conn.execute(
                "UPDATE fall_area_checks SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, check["id"]),
            )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    def _fall_check_correct(
        self, conn: Connection, area: Row, check: Row, f: Fields
    ) -> Response:
        if check["withdrawn"]:
            return self._fall_refusal(
                area, ["this check is withdrawn; restore it before correcting."]
            )
        values = self._fall_check_values(f)
        errors = self._reason_errors(f)
        errors += self._fall_check_value_errors(conn, area, values)
        errors += self._fall_duplicate_check_errors(conn, area, values, check["id"])
        if errors:
            return self._fall_refusal(area, errors)
        changes = "; ".join(
            f"{k} {check[k]} -> {values[k]}"
            for k in CHECK_FIELDS
            if str(check[k]) != values[k]
        )
        if not changes:
            return self._fall_refusal(
                area,
                [
                    (
                        f"Check {check['check_id']} already stands with "
                        "these values; nothing was stored."
                    )
                ],
            )
        note = self._fall_note(
            check["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()} ({changes})",
        )
        conn.execute(
            "UPDATE fall_area_checks SET checked_date=?, checked_by=?, "
            "result=?, findings=?, correction_note=? WHERE id=?",
            (
                values["checked_date"],
                values["checked_by"],
                values["result"],
                values["findings"],
                note,
                check["id"],
            ),
        )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    # -- export -------------------------------------------------------------
    def fall_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "area_id",
                "site",
                "location",
                "protection_system",
                "competent_person",
                "check_interval_days",
                "opened_date",
                "status",
                "last_check_date",
                "last_result",
                "next_due",
                "notes",
                "correction_note",
            ]
        )
        for area, last, category, next_due, _days in self._fall_board_rows(conn):
            writer.writerow(
                [
                    csv_cell(area["area_id"]),
                    csv_cell(area["site_name"]),
                    csv_cell(area["location"]),
                    csv_cell(area["protection_system"]),
                    csv_cell(area["competent_person"]),
                    area["check_interval_days"],
                    area["opened_date"],
                    category,
                    last["checked_date"] if last is not None else "",
                    last["result"] if last is not None else "",
                    next_due,
                    csv_cell(area["notes"]),
                    csv_cell(area["correction_note"]),
                ]
            )
        return self.download("fall-board.csv", out.getvalue())
