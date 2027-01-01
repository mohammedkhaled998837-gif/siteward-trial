"""Electrical board actions: detail, inspections, correction,
withdraw/restore and CSV export. Split from electrical_board.py
by job; ElectricalBoardMixin inherits this.
"""

import csv
import io

from ..importing_common import identity_key
from .board_equipment_common import (
    equipment_correct_form,
    equipment_detail_forms,
    equipment_detail_suffix,
    equipment_reason_form,
    equipment_status,
)
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    interval_days_value,
)
from .drills_actions import csv_cell
from .electrical_board_inspections import ElectricalBoardInspectionsMixin

KINDS = {
    "distribution_panel": "distribution panel",
    "temporary_supply": "temporary supply",
    "generator": "generator",
    "other": "other electrical installation",
}
INSTALL_FIELDS = (
    "kind",
    "location",
    "interval_days",
    "interval_basis",
    "decided_by",
    "in_service_date",
    "notes",
)


board_status = equipment_status


class ElectricalBoardActionsMixin(ElectricalBoardInspectionsMixin):
    # ElectricalBoardMixin provides these; declared for the checker.
    def _electrical_installation(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _electrical_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _electrical_latest(self, conn: Connection) -> dict[int, Row]:
        raise NotImplementedError

    # -- validation -------------------------------------------------------
    def _electrical_install_errors(self, values: dict[str, str]) -> list[str]:
        return self._equipment_field_errors(
            values,
            required=("location", "interval_basis", "decided_by", "in_service_date"),
            kinds=KINDS,
            kind_phrase="installation kind",
        )

    def _electrical_duplicate_errors(
        self,
        conn: Connection,
        site_id: object,
        values: dict[str, str],
        exclude_pk: object = None,
    ) -> list[str]:
        # A respelled location is the same location: compare by
        # identity, not by lower() alone, so one installation is
        # never counted twice on the board.
        wanted = identity_key(values["location"])
        row = next(
            (
                candidate
                for candidate in conn.execute(
                    "SELECT installation_id, location "
                    "FROM electrical_installations "
                    "WHERE site_id=? AND kind=? AND withdrawn=0 "
                    "AND id IS NOT ?",
                    (site_id, values["kind"], exclude_pk),
                ).fetchall()
                if identity_key(candidate[1]) == wanted
            ),
            None,
        )
        if row:
            return [
                (
                    "this site already has a live "
                    f"{KINDS.get(values['kind'], values['kind'])} at "
                    f"{values['location']} ({row[0]}); correct that "
                    "installation or withdraw it first."
                )
            ]
        return []

    # -- detail -----------------------------------------------------------
    def electrical_board_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        record = self._electrical_installation(conn, pk)
        if record is None:
            return self.html(
                "Electrical installation", "<h1>Not found</h1>", "404 Not Found"
            )
        if method == "POST":
            return self._electrical_action(conn, record, f)
        inspections = conn.execute(
            "SELECT * FROM electrical_inspections WHERE installation_id=? "
            "ORDER BY inspected_date DESC, id DESC",
            (record["id"],),
        ).fetchall()
        latest = next((r for r in inspections if not r["withdrawn"]), None)
        _key, label, due = board_status(record, latest, self.today_fn())
        body = (
            f"<h1>{esc(record['installation_id'])} — "
            f"{esc(KINDS.get(record['kind'], record['kind']))}</h1>"
            "<p><a href='/electrical-board'>Electrical board</a></p>"
            f"<p>Site: {esc(record['site_name'])} · location: "
            f"{esc(record['location'])}<br>"
            + equipment_detail_suffix(record, label, due, inspections, None)
        )
        body += equipment_detail_forms(
            record,
            inspections,
            subject="installation",
            inspect_form=self._electrical_inspect_form(),
            correct_form=self._electrical_correct_form(record),
            reason_form=self._electrical_reason_form,
            inspection_correct_form=self._electrical_inspection_correct_form,
        )
        return self.html(f"{record['installation_id']} — electrical", body)

    @staticmethod
    def _electrical_reason_form(
        form: str, title: str, inspection_pk: object = ""
    ) -> str:
        return equipment_reason_form(form, title, inspection_pk)

    def _electrical_correct_form(self, record: Row) -> str:
        return equipment_correct_form(
            record,
            kinds=KINDS,
            fields=INSTALL_FIELDS,
            title="Correct installation",
        )

    # -- actions ----------------------------------------------------------
    def _electrical_action(self, conn: Connection, record: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form == "inspect":
            return self._electrical_inspect(conn, record, f)
        if form == "correct":
            return self._electrical_correct(conn, record, f)
        if form in ("withdraw", "restore"):
            return self._electrical_withdraw(conn, record, f, form)
        if form in ("correct_inspection", "withdraw_inspection", "restore_inspection"):
            return self._electrical_inspection_action(conn, record, f, form)
        return self._electrical_refusal(record, [f"form '{form}' is not known."])

    def _electrical_correct(self, conn: Connection, record: Row, f: Fields) -> Response:
        if record["withdrawn"]:
            return self._electrical_refusal(
                record,
                ["this installation is withdrawn; restore it before correcting."],
            )
        values = {k: f.get(k, "").strip() for k in INSTALL_FIELDS}
        errors = self._electrical_reason_errors(f)
        errors += self._electrical_install_errors(values)
        if self.valid_date(values["in_service_date"]):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (record["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["in_service_date"], "electrical installation"
            )
            if problem:
                errors.append(problem)
        errors += self._equipment_in_service_errors(
            conn,
            record,
            values["in_service_date"],
            table="electrical_inspections",
            fk="installation_id",
            subject="installation",
        )
        if values["kind"] in KINDS and values["location"]:
            errors += self._electrical_duplicate_errors(
                conn, record["site_id"], values, record["id"]
            )
        if errors:
            return self._electrical_refusal(record, errors)
        # 07 is the recorded 7, not a change; compare the number.
        values["interval_days"] = str(interval_days_value(values["interval_days"]))
        changes = "; ".join(
            f"{k} {record[k]} -> {values[k]}"
            for k in INSTALL_FIELDS
            if str(record[k]) != values[k]
        )
        if not changes:
            return self._electrical_refusal(
                record,
                [
                    (
                        f"Installation {record['installation_id']} already "
                        "stands with these values; nothing was changed."
                    )
                ],
            )
        note = self._electrical_note(
            record["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()} ({changes})",
        )
        conn.execute(
            "UPDATE electrical_installations SET kind=?, location=?, "
            "interval_days=?, interval_basis=?, decided_by=?, "
            "in_service_date=?, notes=?, correction_note=? WHERE id=?",
            (
                values["kind"],
                values["location"],
                interval_days_value(values["interval_days"]),
                values["interval_basis"],
                values["decided_by"],
                values["in_service_date"],
                values["notes"],
                note,
                record["id"],
            ),
        )
        conn.commit()
        return self.redirect(f"/electrical-board/{record['id']}")

    def _electrical_withdraw(
        self, conn: Connection, record: Row, f: Fields, form: str
    ) -> Response:
        errors = self._electrical_reason_errors(f)
        if form == "withdraw" and record["withdrawn"]:
            errors.append("this installation is already withdrawn.")
        if form == "restore" and not record["withdrawn"]:
            errors.append("this installation is not withdrawn.")
        if form == "restore" and record["withdrawn"]:
            values = {k: str(record[k]) for k in INSTALL_FIELDS}
            errors += self._electrical_duplicate_errors(
                conn, record["site_id"], values, record["id"]
            )
            # Restoring brings the installation back live at its
            # site, so the same site-life rule as recording it
            # applies: one in service after the site closed
            # (withdrawn before closure, so closure was not
            # blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (record["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(record["in_service_date"]), "electrical installation"
            )
            if problem:
                errors.append(problem)
            # Restoring the installation also revives its
            # standing inspections, so each binds to the
            # site's life like recording or restoring that
            # inspection: one dated after the site closed
            # (installation withdrawn before closure, so
            # closure was not blocked) stays out with it.
            for inspection in conn.execute(
                "SELECT inspected_date FROM electrical_inspections "
                "WHERE installation_id=? AND withdrawn=0 "
                "ORDER BY inspected_date",
                (record["id"],),
            ):
                problem = self.lifecycle_error(
                    site,
                    str(inspection["inspected_date"]),
                    "electrical inspection",
                )
                if problem:
                    errors.append(problem)
                    break
        if errors:
            return self._electrical_refusal(record, errors)
        note = self._electrical_note(
            record["correction_note"],
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by {f['actor'].strip()}: "
            f"{f['reason'].strip()}",
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE electrical_installations SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (f["reason"].strip(), note, record["id"]),
            )
        else:
            conn.execute(
                "UPDATE electrical_installations SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, record["id"]),
            )
        conn.commit()
        return self.redirect(f"/electrical-board/{record['id']}")

    # -- export -----------------------------------------------------------
    def electrical_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "installation_id",
                "site",
                "kind",
                "location",
                "in_service_date",
                "interval_days",
                "interval_basis",
                "decided_by",
                "last_inspection",
                "last_result",
                "next_due",
                "status",
                "notes",
                "correction_note",
            ]
        )
        latest = self._electrical_latest(conn)
        for r in self._electrical_rows(conn):
            last = latest.get(r["id"])
            _key, label, due = board_status(r, last, self.today_fn())
            writer.writerow(
                [
                    csv_cell(r["installation_id"]),
                    csv_cell(r["site_name"]),
                    KINDS.get(r["kind"], r["kind"]),
                    csv_cell(r["location"]),
                    r["in_service_date"],
                    r["interval_days"],
                    csv_cell(r["interval_basis"]),
                    csv_cell(r["decided_by"]),
                    last["inspected_date"] if last else "",
                    last["result"] if last else "",
                    due,
                    label,
                    csv_cell(r["notes"]),
                    csv_cell(r["correction_note"]),
                ]
            )
        return self.download("electrical-board.csv", out.getvalue())
