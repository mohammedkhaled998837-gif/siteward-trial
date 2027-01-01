"""Hazard report import and CSV export pages."""

import csv
import io
import re
from datetime import date
from typing import TYPE_CHECKING

from .. import store
from ..importing_common import canonical_id, csv_records, identity_key, nul_errors
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .csv_upload import decode_csv_upload
from .hazards_common import (
    IMPORT_COLUMNS,
    _csv_cell,
    export_status_and_action,
    hazard_content_key,
    hazard_corrections,
    median_open_age,
    median_open_age_text,
)

# The export writes the import columns plus these four, and the
# importer accepts that exported header back, so the program's own
# export can be re-imported into an empty register. The median is
# derived from the register, never read back as data.
EXPORT_COLUMNS = [
    *IMPORT_COLUMNS,
    "status",
    "action_id",
    "median_open_age_days",
    "correction",
]

_CORRECTION_ENTRY = re.compile(
    r"^(corrected|withdrawn|restored) (\d{4}-\d{2}-\d{2}): (.*)$",
    re.DOTALL,
)


def _correction_entries(text: str) -> list[tuple[str, str, str]] | None:
    """(event, date, detail) entries from an exported correction
    cell, or None when the cell is not in the exported shape."""
    if not text:
        return []
    entries = []
    for part in re.split(
        r"; (?=(?:corrected|withdrawn|restored) \d{4}-\d{2}-\d{2}: )",
        text,
    ):
        match = _CORRECTION_ENTRY.match(part)
        if match is None:
            return None
        entries.append((match.group(1), match.group(2), match.group(3)))
    return entries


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
        parsed_entries: list[list[tuple[str, str, str]]] = []
        if not errors:
            first = text.splitlines()[0] if text.splitlines() else ""
            delimiter = ";" if ";" in first else ","
            records = csv_records(text, delimiter)
            errors.extend(nul_errors(records, EXPORT_COLUMNS))
            rows = [cells for _line, cells in records]
            header = [cell.strip() for cell in rows[0]] if rows else []
            if header not in (IMPORT_COLUMNS, EXPORT_COLUMNS):
                errors.append(
                    "Line 1: the header must be "
                    + delimiter.join(IMPORT_COLUMNS)
                    + " (or the exported header with "
                    "status,action_id,median_open_age_days,correction "
                    "appended)" + f"; this file's header is {delimiter.join(header)!r}."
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
                seen_content: dict[tuple[str, ...], str] = {}
                for line_no, cells in enumerate(rows[1:], start=2):
                    if not any(cell.strip() for cell in cells):
                        continue
                    if len(cells) != len(header):
                        errors.append(
                            f"Line {line_no}: {len(cells)} field(s), "
                            f"the header has {len(header)}; "
                            "the row is not read."
                        )
                        continue
                    values = {
                        name: cell.strip()
                        for name, cell in zip(header, cells, strict=True)
                    }
                    values.setdefault("status", "open")
                    values.setdefault("action_id", "")
                    values.setdefault("correction", "")
                    site = sites.get(identity_key(values["site"]))
                    values["site_id"] = str(site["id"]) if site else ""
                    row_errors = self._hazard_errors(conn, values, with_id=False)
                    if values["status"] == "withdrawn":
                        # A withdrawn row is history, not a live
                        # recording: it may sit beside an identical
                        # live report, and its date may fall outside
                        # the site's life as now recorded (the same
                        # treatment as a removed chemical).
                        row_errors = [
                            e
                            for e in row_errors
                            if not e.startswith("This is identical to live report")
                            and "before opening, is refused" not in e
                            and "dated after closure is refused" not in e
                        ]
                    entries = _correction_entries(values["correction"])
                    if entries is None or any(
                        not self.valid_date(day) for _event, day, _d in entries
                    ):
                        row_errors.append(
                            f"correction {values['correction']!r} is not "
                            "in the exported shape; copy it from the "
                            "export, or clear it and record the "
                            "correction from the report page."
                        )
                        entries = []
                    if values["status"] not in ("open", "withdrawn", "converted"):
                        row_errors.append(
                            f"status {values['status']!r} is not open, "
                            "withdrawn or converted; copy it from the "
                            "export."
                        )
                    elif values["status"] == "converted":
                        row_errors.append(
                            f"Report '{values['report_id']}' is converted "
                            f"to action #{values['action_id'] or '?'} in "
                            "this file; the linked action is not in the "
                            "file, so importing the report would lose "
                            "the link and could spawn a second action. "
                            "Nothing was imported."
                        )
                    elif values["action_id"]:
                        row_errors.append(
                            f"Report '{values['report_id']}' stands as "
                            f"{values['status']} but names action "
                            f"#{values['action_id']}; the linked action "
                            "is not in the file, so importing the "
                            "report would lose the link. Nothing was "
                            "imported."
                        )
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
                    # Only live rows clash on content: a withdrawn
                    # report does not block recording it again, in
                    # this file or on the screen.
                    if values["status"] != "withdrawn":
                        content_key = hazard_content_key(values)
                        if content_key in seen_content:
                            row_errors.append(
                                "This is identical to report "
                                f"'{seen_content[content_key]}' earlier in "
                                "this file; the same report is never "
                                "recorded twice."
                            )
                        else:
                            seen_content[content_key] = values["report_id"]
                    if values["site"] and site is None:
                        row_errors.append(
                            f"Site '{values['site']}' does not exist; "
                            "name a recorded site."
                        )
                    errors.extend(
                        f"Line {line_no}: {problem}" for problem in row_errors
                    )
                    parsed.append(values)
                    parsed_entries.append(entries)
        if errors:
            return self.html(
                "Import reports",
                "<h1>Import reports</h1><p>0 imported.</p>"
                + self.errors_block(errors)
                + "<p><a href='/hazards'>Back to reports</a></p>",
                "400 Bad Request",
            )
        for values, entries in zip(parsed, parsed_entries, strict=True):
            withdrawn = values["status"] == "withdrawn"
            reason = ""
            if withdrawn:
                reason = next(
                    (
                        detail
                        for event, _day, detail in reversed(entries)
                        if event == "withdrawn"
                    ),
                    "imported as withdrawn from an export; no reason was in the file",
                )
            cur = conn.execute(
                "INSERT INTO hazard_reports(report_id,kind,site_id,"
                "reported_date,reporter,location,description,"
                "immediate_action,withdrawn,withdraw_reason) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    values["report_id"],
                    values["kind"],
                    values["site_id"],
                    values["reported_date"],
                    values["reporter"],
                    values["location"],
                    values["description"],
                    values["immediate_action"],
                    1 if withdrawn else 0,
                    reason,
                ),
            )
            for event, day, detail in entries:
                store.audit(
                    conn,
                    "hazard_report",
                    cur.lastrowid,
                    event,
                    detail,
                    on=date.fromisoformat(day),
                )
        store.audit(
            conn,
            "hazard_report",
            "",
            "imported",
            f"{len(parsed)} report(s): " + ", ".join(v["report_id"] for v in parsed),
            on=self.today_fn(),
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
            [
                *IMPORT_COLUMNS,
                "status",
                "action_id",
                "median_open_age_days",
                "correction",
            ]
        )
        for r in conn.execute(
            "SELECT h.*, s.name site_name, a.status action_status "
            "FROM hazard_reports h "
            "JOIN sites s ON s.id=h.site_id "
            "LEFT JOIN actions a ON a.id=h.action_id "
            "ORDER BY h.reported_date, h.id"
        ):
            status, action_id = export_status_and_action(r)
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
                    status,
                    action_id,
                    median_open_age_text(median_age),
                    _csv_cell(
                        "; ".join(
                            f"{c['event']} {c['event_date']}: {c['detail']}"
                            for c in hazard_corrections(conn, r["id"])
                        )
                    ),
                ]
            )
        return self.download("hazard-reports.csv", out.getvalue())
