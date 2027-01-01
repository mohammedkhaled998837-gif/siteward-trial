"""Equipment register import and CSV export pages."""

import csv
import io

from .. import store
from ..importing_common import _check_headers, _read, identity_key
from .common import Connection, Fields, Files, Response, esc
from .equipment_common import (
    IMPORT_COLUMNS,
    EquipmentBaseMixin,
    _validate_item,
    equipment_site,
    equipment_state,
)


class EquipmentImportMixin(EquipmentBaseMixin):
    # -- import / export ------------------------------------------------
    def equipment_import(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        encoding = f.get("encoding", "").strip()
        upload = files.get("file")
        if encoding not in ("utf-8", "windows-1256"):
            return self._refuse(
                [
                    (
                        "Choose the file encoding (UTF-8 or Windows-1256); "
                        "0 imported — no encoding is guessed."
                    )
                ]
            )
        if upload is None or not upload[2]:
            return self._refuse(["No file was uploaded; 0 imported."])
        try:
            text = upload[2].decode(encoding)
        except UnicodeDecodeError:
            return self._refuse(
                [
                    (
                        f"The file is not valid {encoding}; 0 imported — choose "
                        "the encoding the file was saved in."
                    )
                ]
            )
        headers, rows, errors, delimiter, header_line = _read(text)
        if headers is None:
            return self._refuse(errors)
        if not _check_headers(headers, IMPORT_COLUMNS, errors, header_line=header_line):
            return self._refuse([*errors, "0 imported."])
        existing = {
            identity_key(r[0])
            for r in conn.execute("SELECT item_id FROM equipment_items")
        }
        cleaned_rows: list[dict[str, str]] = []
        for line, row in rows:
            if row.get("__extra__"):
                errors.append(
                    f"Line {line}: {row['__extra__']} extra field(s) beyond "
                    "the header; nothing from this row was imported."
                )
                continue
            row_errors, cleaned = _validate_item(row, existing)
            if not row_errors:
                problem = self.lifecycle_error(
                    equipment_site(conn, cleaned["site"]),
                    self.today_fn().isoformat(),
                    "equipment registration",
                )
                if problem:
                    row_errors.append(problem)
            if row_errors:
                errors.extend(f"Line {line}: {e}" for e in row_errors)
            else:
                existing.add(identity_key(cleaned["item_id"]))
                cleaned_rows.append(cleaned)
        if errors:
            return self._refuse(
                [
                    *errors,
                    (
                        f"0 imported (delimiter '{delimiter}'); fix every line "
                        "and import the whole file again — nothing was half-imported."
                    ),
                ]
            )
        if not cleaned_rows:
            return self._refuse(
                [
                    (
                        f"0 imported (delimiter '{delimiter}'): the file has a "
                        "header and no item rows."
                    )
                ]
            )
        for cleaned in cleaned_rows:
            conn.execute(
                "INSERT INTO equipment_items(item_id,kind,description,site,"
                "basis,interval_days) VALUES(?,?,?,?,?,?)",
                (
                    cleaned["item_id"],
                    cleaned["kind"],
                    cleaned["description"],
                    cleaned["site"],
                    cleaned["basis"],
                    cleaned["interval_days"],
                ),
            )
        store.audit(
            conn,
            "equipment",
            upload[0],
            "imported",
            f"{len(cleaned_rows)} items",
            on=self.today_fn(),
        )
        return self.html(
            "Equipment",
            f"<div class='ok'>{len(cleaned_rows)} imported "
            f"(delimiter '{esc(delimiter)}').</div>"
            "<p><a href='/equipment'>Equipment</a></p>",
        )

    def equipment_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn()
        out = io.StringIO()
        writer = csv.writer(out)

        def cell(value: object) -> str:
            text = "" if value is None else str(value)
            # A spreadsheet must never run a register field as a formula.
            return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

        writer.writerow(
            [
                "item_id",
                "kind",
                "description",
                "site",
                "basis",
                "interval_days",
                "state",
                "next_due",
                "last_inspection_date",
                "last_result",
                "assigned_to",
                "correction_note",
            ]
        )
        for item in conn.execute(
            "SELECT * FROM equipment_items ORDER BY item_id"
        ).fetchall():
            latest = self._latest_inspection(conn, item["id"])
            label, next_due, _cleared = equipment_state(item, latest, today)
            assignment = self._open_assignment(conn, item["id"])
            writer.writerow(
                [
                    cell(item["item_id"]),
                    cell(item["kind"]),
                    cell(item["description"]),
                    cell(item["site"]),
                    cell(item["basis"]),
                    cell(item["interval_days"]),
                    cell(label),
                    cell(next_due),
                    cell(latest["inspection_date"] if latest else ""),
                    cell(latest["result"] if latest else ""),
                    cell(assignment["employee_id"] if assignment else ""),
                    cell(item["correction_note"]),
                ]
            )
        return self.download("equipment-register.csv", out.getvalue())
