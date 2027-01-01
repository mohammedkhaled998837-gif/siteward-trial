"""Chemical inventory CSV import/export (see chemicals.py)."""

import csv
import io

from ..importing_common import csv_records, nul_errors
from .chemicals_common import COLUMNS, chemical_errors, expiry_error, key
from .common import Connection, Fields, Files, PageMixin, Response, esc

# The export writes the import columns plus these three, and the
# importer accepts that exported header back, so the program's own
# export can be re-imported into an empty database.
EXPORT_COLUMNS = [
    *COLUMNS,
    "sds_on_file",
    "sds_filename",
    "status",
    "container_expiry_date",
    "correction_note",
]


class ChemicalsImportMixin(PageMixin):
    def chemicals_import(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method != "POST":
            return self.redirect("/chemicals")
        encoding = (f.get("encoding") or "").strip()
        upload = files.get("file")
        errors: list[str] = []
        if encoding not in ("utf-8", "windows-1256"):
            errors.append("choose the file encoding: UTF-8 or Windows-1256")
        if upload is None or not upload[2]:
            errors.append("choose the inventory CSV file")
        text = ""
        if not errors:
            assert upload is not None
            try:
                text = upload[2].decode(encoding)
            except UnicodeDecodeError:
                errors.append(
                    f"the file is not {encoding}; nothing was imported — "
                    "choose the encoding the file was saved in"
                )
        rows: list[dict[str, str]] = []
        if text:
            first = text.splitlines()[0] if text.splitlines() else ""
            delimiter = ";" if ";" in first and "," not in first else ","
            records = csv_records(text, delimiter)
            errors.extend(nul_errors(records, EXPORT_COLUMNS))
            headers = [h.strip() for h in records[0][1]] if records else []
            if headers not in (COLUMNS, EXPORT_COLUMNS):
                errors.append(
                    "header must be exactly: "
                    + ",".join(COLUMNS)
                    + " (or the exported header with "
                    "sds_on_file,sds_filename,status appended)"
                    + f" (delimiter read as {delimiter!r})"
                )
            elif not errors:
                exported = headers == EXPORT_COLUMNS
                sites = {
                    key(r["name"]): r["id"]
                    for r in conn.execute("SELECT id, name FROM sites")
                }
                # The removed-row identity carries every exported
                # field that tells one removed batch from another,
                # container expiry and removal history included:
                # two batches alike in product, quantity and SDS
                # but expiring on different dates (or removed on
                # different days) are distinct history, and an
                # export holding both re-imports whole.
                removed_recorded = {
                    (
                        r["site_id"],
                        key(r["product_identifier"]),
                        r["manufacturer"],
                        r["hazard_wording"],
                        r["work_area"],
                        r["quantity"],
                        r["unit"],
                        r["sds_revision_date"],
                        r["sds_accessible_at"],
                        r["sds_filename"],
                        r["container_expiry_date"] or "",
                        r["correction_note"] or "",
                    )
                    for r in conn.execute(
                        "SELECT * FROM chemicals WHERE status='removed'"
                    )
                }
                seen: set[tuple[int, str]] = set()
                for lineno, cells in records[1:]:
                    values = {
                        name: (cells[i] if i < len(cells) else "").strip()
                        for i, name in enumerate(headers)
                    }
                    if exported:
                        # Undo the export's formula escape ('=, '+, '-, '@)
                        # so a cell reads back as it was registered.
                        values = {
                            name: (
                                value[1:]
                                if value[:1] == "'"
                                and value[1:2] in ("=", "+", "-", "@")
                                else value
                            )
                            for name, value in values.items()
                        }
                    else:
                        values |= {
                            "sds_on_file": "no",
                            "sds_filename": "",
                            "status": "present",
                            "container_expiry_date": "",
                            "correction_note": "",
                        }
                    site_id = sites.get(key(values["site"]))
                    if site_id is None:
                        errors.append(
                            f"Line {lineno}: site {values['site']!r} does not exist"
                        )
                        continue
                    row_errors = chemical_errors(
                        conn,
                        str(site_id),
                        {k: values[k] for k in COLUMNS[1:]},
                        self.today_fn(),
                        present=values["status"] != "removed",
                    )
                    xerr = expiry_error(values["container_expiry_date"])
                    if xerr:
                        row_errors.append(xerr)
                    if values["status"] not in ("present", "removed"):
                        row_errors.append(
                            f"status {values['status']!r} is not present "
                            "or removed; copy it from the export"
                        )
                    if values["sds_on_file"] not in ("yes", "no"):
                        row_errors.append(
                            f"sds_on_file {values['sds_on_file']!r} is not "
                            "yes or no; copy it from the export"
                        )
                    if values["status"] == "removed":
                        # A removed row is history, not a second present
                        # registration: it may sit beside a present row
                        # with the same identifier, as the export holds
                        # after a removal and re-registration. The same
                        # removed row recorded again is a duplicate.
                        recorded = (
                            site_id,
                            key(values["product_identifier"]),
                            values["manufacturer"],
                            values["hazard_wording"],
                            values["work_area"],
                            values["quantity"],
                            values["unit"],
                            values["sds_revision_date"],
                            values["sds_accessible_at"],
                            values["sds_filename"],
                            values["container_expiry_date"],
                            values["correction_note"],
                        )
                        if recorded in removed_recorded:
                            row_errors.append(
                                f"{values['product_identifier']} is already "
                                "recorded as removed at this site with the "
                                "same details; the same removed row is not "
                                "imported twice"
                            )
                        # The same removed row twice in one file is
                        # the same duplicate as against the register:
                        # remember it, so the second copy is refused
                        # by line instead of doubling the history.
                        removed_recorded.add(recorded)
                    else:
                        marker = (site_id, key(values["product_identifier"]))
                        if values["product_identifier"] and marker in seen:
                            row_errors.append(
                                f"{values['product_identifier']} appears twice "
                                "in this file for the same site"
                            )
                        seen.add(marker)
                    errors.extend(f"Line {lineno}: {e}" for e in row_errors)
                    if not row_errors:
                        rows.append(values | {"_site_id": str(site_id)})
        if errors:
            return self.html(
                "Chemicals import",
                "<h1>Chemicals import</h1><div class='err'>"
                f"<p>0 imported. {len(errors)} error(s):</p><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul></div><p><a href='/chemicals'>Back</a></p>",
                "400 Bad Request",
            )
        for values in rows:
            # sds_filename is kept as the name of the file to re-attach;
            # no SDS bytes travel in a CSV, so sds_data stays empty and
            # the row shows as SDS missing, never as covered.
            conn.execute(
                "INSERT INTO chemicals (site_id, product_identifier,"
                " manufacturer, hazard_wording, work_area, quantity, unit,"
                " sds_revision_date, sds_accessible_at, sds_filename, status,"
                " container_expiry_date, correction_note)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    int(values["_site_id"]),
                    values["product_identifier"],
                    values["manufacturer"],
                    values["hazard_wording"],
                    values["work_area"],
                    values["quantity"],
                    values["unit"],
                    values["sds_revision_date"],
                    values["sds_accessible_at"],
                    values["sds_filename"],
                    values["status"],
                    values["container_expiry_date"],
                    values["correction_note"],
                ),
            )
        conn.execute(
            "INSERT INTO audit_log (entity, entity_id, event, detail, event_date)"
            " VALUES ('chemical', '', 'inventory_imported', ?, ?)",
            (f"{len(rows)} rows", self.today_fn().isoformat()),
        )
        conn.commit()
        return self.redirect("/chemicals")

    def chemicals_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(EXPORT_COLUMNS)
        for r in conn.execute(
            "SELECT c.*, s.name AS site_name FROM chemicals c"
            " JOIN sites s ON s.id=c.site_id"
            " ORDER BY s.name, c.product_identifier"
        ):
            cells = [
                r["site_name"],
                r["product_identifier"],
                r["manufacturer"],
                r["hazard_wording"],
                r["work_area"],
                r["quantity"],
                r["unit"],
                r["sds_revision_date"],
                r["sds_accessible_at"],
                "yes" if r["sds_data"] is not None else "no",
                r["sds_filename"],
                r["status"],
                r["container_expiry_date"],
                r["correction_note"] or "",
            ]
            writer.writerow(
                ["'" + c if c[:1] in ("=", "+", "-", "@") else c for c in cells]
            )
        return self.download("chemicals.csv", out.getvalue())
