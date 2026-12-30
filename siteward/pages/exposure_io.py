"""Exposure lab CSV import and register export.

Import reads the declared columns with the encoding the manager
chooses, names every error with its line number, and imports
nothing when any line is wrong, so a corrected lab file never
half-lands and the same file twice never doubles a sample.
"""

import csv
import io
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import cast

from .. import store
from ..importing_common import csv_records, nul_errors
from .common import Connection, Fields, Files, PageMixin, Response, Row
from .csv_upload import decode_csv_upload
from .drills_csv import csv_cell as _csv_cell

IMPORT_COLUMNS = [
    "sample_id",
    "site",
    "agent",
    "task_area",
    "sampled_date",
    "sampled_by",
    "worker_or_area",
    "measured_value",
    "unit",
    "limit_value",
    "limit_basis",
    "averaging_period",
    "notes",
]


def _percent(row: Row) -> Decimal:
    measured = Decimal(str(row["measured_value"]))
    limit = Decimal(str(row["limit_value"]))
    # Two places: 37.5 against a limit of 50 is 75.00% of limit.
    # A tiny entered limit makes a percent with more integer
    # digits than the default context holds (1 against 1e-999 is
    # 10**1001 percent); widen the context to the digits the
    # exact quotient needs instead of overflowing the quantize.
    digits = measured.adjusted() - limit.adjusted() + 6
    with localcontext() as context:
        context.prec = max(28, digits)
        return (measured * 100 / limit).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )


def _status(row: Row) -> str:
    if row["withdrawn"]:
        return "withdrawn"
    measured = Decimal(str(row["measured_value"]))
    limit = Decimal(str(row["limit_value"]))
    if measured > limit:
        return "over limit"
    if measured == limit:
        return "at limit"
    return "under limit"


class ExposureIoMixin(PageMixin):
    # Provided by ExposureMixin, which combines this mixin.
    def _sample_errors(
        self, conn: Connection, values: dict[str, str], *, with_id: bool
    ) -> list[str]:
        raise NotImplementedError

    def _insert(self, conn: Connection, values: dict[str, str]) -> int:
        raise NotImplementedError

    # -- import / export --------------------------------------------------
    def exposure_import(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        _encoding, text, errors = decode_csv_upload(f, files, "")
        delimiter = ","
        parsed: list[dict[str, str]] = []
        if not errors:
            lines = text.splitlines()
            first = lines[0] if lines else ""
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
                sites = {r["name"]: r for r in conn.execute("SELECT * FROM sites")}
                existing = {
                    str(r[0]).lower()
                    for r in conn.execute("SELECT sample_id FROM exposure_samples")
                }
                seen: set[str] = set()
                for line_no, cells in enumerate(rows[1:], start=2):
                    if not any(cell.strip() for cell in cells):
                        continue
                    if len(cells) != len(IMPORT_COLUMNS):
                        errors.append(
                            f"Line {line_no}: {len(cells)} field(s), the "
                            f"header has {len(IMPORT_COLUMNS)}; the row "
                            "is not read."
                        )
                        continue
                    values = {
                        name: cell.strip()
                        for name, cell in zip(IMPORT_COLUMNS, cells, strict=True)
                    }
                    site = sites.get(values["site"])
                    values["site_id"] = str(site["id"]) if site else ""
                    row_errors = self._sample_errors(conn, values, with_id=False)
                    if not values["sample_id"]:
                        row_errors.insert(0, "sample_id is empty; it is the identity.")
                    elif values["sample_id"].lower() in seen:
                        row_errors.append(
                            f"Sample ID '{values['sample_id']}' appears "
                            "again in this file; the same sample is "
                            "never recorded twice."
                        )
                    elif values["sample_id"].lower() in existing:
                        row_errors.append(
                            f"Sample ID '{values['sample_id']}' is already "
                            "recorded; the same sample is never "
                            "recorded twice."
                        )
                    seen.add(values["sample_id"].lower())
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
                "Import exposure samples",
                "<h1>Import exposure samples</h1><p>0 imported.</p>"
                + self.errors_block(errors)
                + "<p><a href='/exposure'>Back to exposure monitoring</a></p>",
                "400 Bad Request",
            )
        for values in parsed:
            self._insert(conn, values)
        store.audit(
            conn,
            "exposure_sample",
            "",
            "imported",
            f"{len(parsed)} sample(s): " + ", ".join(v["sample_id"] for v in parsed),
        )
        delimiter_name = "semicolon" if delimiter == ";" else "comma"
        return self.html(
            "Import exposure samples",
            "<h1>Import exposure samples</h1>"
            f"<p>{len(parsed)} imported (delimiter: {delimiter_name}).</p>"
            "<p><a href='/exposure'>Back to exposure monitoring</a></p>",
        )

    def exposure_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        rows = cast(
            list[Row],
            conn.execute(
                "SELECT e.*, s.name AS site_name, a.title AS action_title, "
                "a.status AS action_status FROM exposure_samples e "
                "JOIN sites s ON s.id=e.site_id "
                "LEFT JOIN actions a ON a.id=e.action_id "
                "ORDER BY e.sampled_date, e.id"
            ).fetchall(),
        )
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "sample_id",
                "site",
                "agent",
                "task_area",
                "sampled_date",
                "sampled_by",
                "worker_or_area",
                "measured_value",
                "unit",
                "limit_value",
                "limit_basis",
                "averaging_period",
                "percent_of_limit",
                "status",
                "action_title",
                "action_status",
                "notes",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        r["sample_id"],
                        r["site_name"],
                        r["agent"],
                        r["task_area"],
                        r["sampled_date"],
                        r["sampled_by"],
                        r["worker_or_area"],
                        r["measured_value"],
                        r["unit"],
                        r["limit_value"],
                        r["limit_basis"],
                        r["averaging_period"],
                        str(_percent(r)),
                        _status(r),
                        r["action_title"] or "",
                        r["action_status"] or "",
                        r["notes"],
                    ]
                ]
            )
        return self.download("exposure-monitoring.csv", out.getvalue())
