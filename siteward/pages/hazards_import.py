"""Hazard report import and CSV export pages."""

import csv
import io
from typing import TYPE_CHECKING

from .. import store
from ..importing_common import canonical_id, csv_records, identity_key, nul_errors
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .csv_upload import decode_csv_upload
from .hazards_common import (
    IMPORT_COLUMNS,
    _csv_cell,
    _status,
    median_open_age,
    median_open_age_text,
)


class HazardsImportMixin(PageMixin):
    if TYPE_CHECKING:

        def _hazard_errors(
            self, conn: Connection, values: dict[str, str], *, with_id: bool
        ) -> list[str]: ...

    def hazards_import(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        encoding, text, errors = decode_csv_upload(
            f, files, " Choose the encoding the file was saved in."
        )
        delimiter = ","
        parsed: list[dict[str, str]] = []
        if not errors:
            first = text.splitlines()[0] if text.splitlines() else ""
            delimiter = ";" if ";" in first else ","
            records = csv_records(text, delimiter)
            errors.extend(nul_errors(records, IMPORT_COLUMNS))
            rows = [cells for _line, cells in records]
            header = [cell.strip() for cell in rows[0]] if rows else []
            if header != IMPORT_COLUMNS:
                errors.append(
                    "Line 1: the header must be "
                    + delimiter.join(IMPORT_COLUMNS)
                    + f"; this file's header is {delimiter.join(header)!r}."
                )
            elif not errors:
                sites = {
                    identity_key(r["name"]): r
                    for r in conn.execute("SELECT * FROM sites")
                }
                existing = {
                    identity_key(r[0])
                    for r in conn.execute("SELECT report_id FROM hazard_reports")
                }
                seen: set[str] = set()
                for line_no, cells in enumerate(rows[1:], start=2):
                    if not any(cell.strip() for cell in cells):
                        continue
                    if len(cells) != len(IMPORT_COLUMNS):
                        errors.append(
                            f"Line {line_no}: {len(cells)} field(s), "
                            f"the header has {len(IMPORT_COLUMNS)}; "
                            "the row is not read."
                        )
                        continue
                    values = {
                        name: cell.strip()
                        for name, cell in zip(IMPORT_COLUMNS, cells, strict=True)
                    }
                    site = sites.get(identity_key(values["site"]))
                    values["site_id"] = str(site["id"]) if site else ""
                    row_errors = self._hazard_errors(conn, values, with_id=False)
                    values["report_id"] = canonical_id(values["report_id"])
                    if not values["report_id"]:
                        row_errors.insert(
                            0, "Report id is required; it is the identity."
                        )
                    elif identity_key(values["report_id"]) in seen:
                        row_errors.append(
                            f"Report id '{values['report_id']}' appears "
                            "again in this file; the same report is "
                            "never recorded twice."
                        )
                    elif identity_key(values["report_id"]) in existing:
                        row_errors.append(
                            f"Report id '{values['report_id']}' is already "
                            "recorded; the same report is never recorded "
                            "twice."
                        )
                    seen.add(identity_key(values["report_id"]))
                    if values["site"] and site is None:
                        row_errors.append(
                            f"Site '{values['site']}' does not exist; "
                            "name a recorded site."
                        )
                    errors.extend(
                        f"Line {line_no}: {problem}" for problem in row_errors
                    )
                    parsed.append(values)
        if errors:
            return self.html(
                "Import reports",
                "<h1>Import reports</h1><p>0 imported.</p>"
                + self.errors_block(errors)
                + "<p><a href='/hazards'>Back to reports</a></p>",
                "400 Bad Request",
            )
        for values in parsed:
            conn.execute(
                "INSERT INTO hazard_reports(report_id,kind,site_id,"
                "reported_date,reporter,location,description,"
                "immediate_action) VALUES(?,?,?,?,?,?,?,?)",
                (
                    values["report_id"],
                    values["kind"],
                    values["site_id"],
                    values["reported_date"],
                    values["reporter"],
                    values["location"],
                    values["description"],
                    values["immediate_action"],
                ),
            )
        store.audit(
            conn,
            "hazard_report",
            "",
            "imported",
            f"{len(parsed)} report(s): " + ", ".join(v["report_id"] for v in parsed),
        )
        delimiter_name = "semicolon" if delimiter == ";" else "comma"
        return self.html(
            "Import reports",
            "<h1>Import reports</h1>"
            f"<p>{len(parsed)} imported, read with a {delimiter_name} "
            f"delimiter as {esc(encoding)}.</p>"
            "<p><a href='/hazards'>Back to reports</a></p>",
        )

    def hazards_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        median_age, _open_count = median_open_age(conn, self.today_fn())
        writer.writerow(
            [*IMPORT_COLUMNS, "status", "action_id", "median_open_age_days"]
        )
        for r in conn.execute(
            "SELECT h.*, s.name site_name FROM hazard_reports h "
            "JOIN sites s ON s.id=h.site_id ORDER BY h.reported_date, h.id"
        ):
            writer.writerow(
                [
                    _csv_cell(r["report_id"]),
                    r["kind"],
                    _csv_cell(r["site_name"]),
                    r["reported_date"],
                    _csv_cell(r["reporter"]),
                    _csv_cell(r["location"]),
                    _csv_cell(r["description"]),
                    _csv_cell(r["immediate_action"]),
                    _status(r),
                    r["action_id"] or "",
                    median_open_age_text(median_age),
                ]
            )
        return self.download("hazard-reports.csv", out.getvalue())
