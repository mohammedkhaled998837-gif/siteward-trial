"""Chemical inventory CSV import/export (see chemicals.py)."""

import csv
import io

from ..importing_common import csv_records, nul_errors
from .chemicals_common import COLUMNS, chemical_errors, key
from .common import Connection, Fields, Files, PageMixin, Response, esc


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
            errors.extend(nul_errors(records, COLUMNS))
            headers = [h.strip() for h in records[0][1]] if records else []
            if headers != COLUMNS:
                errors.append(
                    "header must be exactly: "
                    + ",".join(COLUMNS)
                    + f" (delimiter read as {delimiter!r})"
                )
            elif not errors:
                sites = {
                    key(r["name"]): r["id"]
                    for r in conn.execute("SELECT id, name FROM sites")
                }
                seen: set[tuple[int, str]] = set()
                for lineno, cells in records[1:]:
                    values = {
                        name: (cells[i] if i < len(cells) else "").strip()
                        for i, name in enumerate(COLUMNS)
                    }
                    site_id = sites.get(key(values["site"]))
                    if site_id is None:
                        errors.append(
                            f"Line {lineno}: site {values['site']!r} does not exist"
                        )
                        continue
                    row_errors = chemical_errors(
                        conn, str(site_id), {k: values[k] for k in COLUMNS[1:]}
                    )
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
            conn.execute(
                "INSERT INTO chemicals (site_id, product_identifier,"
                " manufacturer, hazard_wording, work_area, quantity, unit,"
                " sds_revision_date, sds_accessible_at)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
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
        writer.writerow([*COLUMNS, "sds_on_file", "sds_filename", "status"])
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
            ]
            writer.writerow(
                ["'" + c if c[:1] in ("=", "+", "-", "@") else c for c in cells]
            )
        return self.download("chemicals.csv", out.getvalue())
