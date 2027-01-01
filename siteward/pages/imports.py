"""Import pages: roster and hours CSV upload and confirm."""

import hashlib
import json
import re
import unicodedata

from .. import importing, store
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    esc,
    worker_company_ended,
)
from .imports_page import ImportsPageMixin


class ImportsMixin(ImportsPageMixin):
    def _parse_import(
        self, conn: Connection, kind: str, text: str
    ) -> tuple[list[importing.ImportRow], list[str], str]:
        sites = {r["name"]: r for r in conn.execute("SELECT * FROM sites")}
        site_names = set(sites)
        fmt = store.get_setting(conn, "import_date_format")
        if kind == "roster":
            rows, errors, delimiter = importing.parse_roster(
                text,
                site_names=site_names,
                slash_format=fmt,
                company_kinds={
                    r["name"]: r["kind"]
                    for r in conn.execute("SELECT name, kind FROM companies")
                },
                company_ended={
                    r["name"]: r["ended_date"]
                    for r in conn.execute("SELECT name, ended_date FROM companies")
                    if r["ended_date"]
                },
                existing_employee_ids=[
                    r["employee_id"]
                    for r in conn.execute("SELECT employee_id FROM workers")
                ],
                today=self.today_fn(),
                future_horizon_days=store.future_horizon_days(conn),
            )
        else:
            workers = list(conn.execute("SELECT employee_id, hire_date FROM workers"))
            employee_ids = {r["employee_id"] for r in workers}
            rows, errors, delimiter = importing.parse_hours(
                text,
                site_names=site_names,
                employee_ids=employee_ids,
                hire_dates={
                    r["employee_id"]: r["hire_date"] for r in workers if r["hire_date"]
                },
                existing_keys=store.existing_hours_keys(conn),
                existing_periods=store.existing_hours_periods(conn),
                slash_format=fmt,
                grain=store.get_setting(conn, "hours_grain"),
                allocation=store.get_setting(conn, "hours_allocation"),
                worker_company_ended=worker_company_ended(conn),
                today=self.today_fn(),
                future_horizon_days=store.future_horizon_days(conn),
            )
        kept: list[importing.ImportRow] = []
        for row in rows:
            if kind == "roster":
                # A roster row updating a recorded worker must not
                # rename them away from a live name-only case or
                # move their hire date after their own records —
                # the same guards as the worker edit screen.
                existing = next(
                    (
                        w
                        for w in conn.execute("SELECT * FROM workers")
                        if importing.identity_key(w["employee_id"])
                        == importing.identity_key(
                            importing.text_field(row, "employee_id")
                        )
                    ),
                    None,
                )
                if existing is not None:
                    problem = ""
                    if store.name_key(
                        importing.text_field(row, "full_name")
                    ) != store.name_key(existing["full_name"]):
                        orphaned = store.live_name_only_cases(
                            conn, existing["full_name"]
                        )
                        if orphaned:
                            problem = (
                                f"renaming {existing['full_name']} "
                                f"to {row['full_name']} would orphan "
                                f"{len(orphaned)} live injury "
                                "case(s) recorded under the name "
                                f"{existing['full_name']} with no "
                                "employee ID; link or withdraw them "
                                "first"
                            )
                    if not problem and importing.text_field(row, "hire_date"):
                        earlier = store.worker_records_before(
                            conn,
                            existing["employee_id"],
                            existing["full_name"],
                            importing.text_field(row, "hire_date"),
                        )
                        if earlier:
                            problem = (
                                f"hire_date {row['hire_date']} is "
                                f"after {len(earlier)} existing "
                                "record(s) dated before hire "
                                f"(earliest: {earlier[0][0]} "
                                f"{earlier[0][1]})"
                            )
                    if problem:
                        errors.append(
                            f"Line {row['line']}: {problem}; the "
                            "row is refused and nothing from it "
                            "was imported."
                        )
                        continue
            site = sites.get(importing.text_field(row, "site"))
            closed = site["closed_date"] if site else ""
            opened = site["opened_date"] if site else ""
            if (
                kind == "hours"
                and opened
                and importing.text_field(row, "period_start") < opened
            ):
                errors.append(
                    f"Line {row['line']}: site '{row['site']}' opened "
                    f"{opened}; hours period {row['period_start']} to "
                    f"{row['period_end']} starts before opening and "
                    "is refused."
                )
            elif closed and kind == "roster":
                errors.append(
                    f"Line {row['line']}: site '{row['site']}' is "
                    f"closed ({closed}); new roster rows for a closed "
                    "establishment are refused."
                )
            elif closed and importing.text_field(row, "period_end") > closed:
                errors.append(
                    f"Line {row['line']}: site '{row['site']}' is "
                    f"closed ({closed}); hours period "
                    f"{row['period_start']} to {row['period_end']} "
                    "runs past closure and is refused."
                )
            else:
                kept.append(row)
        return kept, errors, delimiter

    def _do_import(
        self, conn: Connection, kind: str, rows: list[importing.ImportRow]
    ) -> tuple[str, str]:
        if kind == "roster":
            added, updated, unchanged, changes = store.import_roster_rows(conn, rows)
            return (
                (
                    f"Roster imported: {added} added, {updated} updated, "
                    f"{unchanged} unchanged."
                ),
                json.dumps(changes),
            )
        count, hours_changes = store.import_hours_rows(conn, rows)
        return (
            f"Hours imported: {count} row(s).",
            json.dumps(hours_changes),
        )

    def import_upload(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        kind: str,
    ) -> Response:
        if method != "POST" or "file" not in files:
            return self.redirect("/import")
        if not store.get_setting(conn, "import_date_format"):
            return self.html(
                "Import",
                self.errors_block(
                    [
                        (
                            "Choose the import date format in Settings first — slash "
                            "dates are never guessed. 0 imported."
                        )
                    ]
                )
                + "<p><a href='/settings'>Settings</a></p>",
            )
        if kind == "hours" and not store.get_setting(conn, "hours_grain"):
            return self.html(
                "Import",
                self.errors_block(
                    ["Choose how hours are supplied in Settings first. 0 imported."]
                )
                + "<p><a href='/settings'>Settings</a></p>",
            )
        filename, _ctype, data = files["file"]
        encoding = f.get("encoding", "")
        if encoding not in ("utf-8", "windows-1256"):
            # The encoding is a closed choice, read as typed: an
            # unoffered value (banana, UTF-8, a VT-padded utf-8) is
            # refused naming the encoding field and what was typed,
            # instead of a bare "choose" that hides the fault. Empty
            # stays the required-choice refusal; 0 imported either way.
            if not encoding:
                problem = (
                    "Choose the file encoding (UTF-8 or Windows-1256) — it "
                    "is never guessed. 0 imported."
                )
            else:
                control = next(
                    (
                        char
                        for char in encoding
                        if char != "\t" and unicodedata.category(char) == "Cc"
                    ),
                    None,
                )
                if control is not None:
                    problem = (
                        "The file encoding contains the control character "
                        f"U+{ord(control):04X} — choose UTF-8 or "
                        "Windows-1256 without control characters. "
                        "0 imported."
                    )
                else:
                    problem = (
                        f"The file encoding '{encoding}' is not one of "
                        "the choices offered; choose UTF-8 or "
                        "Windows-1256. 0 imported."
                    )
            return self.html(
                "Import",
                self.errors_block([problem]),
            )
        content_hash = hashlib.sha256(data).hexdigest()
        already = store.applied_file(conn, kind, content_hash)
        if already is not None:
            return self.html(
                "Import rejected",
                "<div class='err'><b>This exact file was already applied</b> "
                f"as batch #{already['id']} on {esc(already['applied_date'])} "
                f"({esc(already['filename'])}). Rejected: 0 imported, "
                "totals unchanged.</div>"
                "<p><a href='/import'>Back to import</a></p>",
            )
        try:
            text = data.decode("utf-8-sig" if encoding == "utf-8" else "cp1256")
        except UnicodeDecodeError:
            return self.html(
                "Import",
                self.errors_block(
                    [
                        (
                            f"'{filename}' cannot be read as {encoding} encoding. "
                            "If Excel saved it on Windows, choose Windows-1256; "
                            "otherwise export as UTF-8. 0 imported — no character "
                            "was dropped or replaced."
                        )
                    ]
                ),
            )
        rows, errors, delimiter = self._parse_import(conn, kind, text)
        delimiter_name = "semicolon (;)" if delimiter == ";" else "comma (,)"
        if not errors:
            message, reversal = self._do_import(conn, kind, rows)
            batch = store.record_applied_file(
                conn,
                kind,
                filename,
                content_hash,
                len(rows),
                reversal,
                on=self.today_fn(),
            )
            return self.html(
                "Import",
                f"<div class='ok'>{esc(message)} Batch #{batch}. "
                f"Delimiter: {delimiter_name}.</div>"
                "<p><a href='/import'>Import another file</a> · "
                "<a href='/workers'>Workers</a></p>",
            )
        # Each distinct upload keeps its own pending file: another
        # window's upload must not replace this one, or confirming
        # here would import the other window's file. Re-uploading
        # the exact same file while it is still held reuses that
        # pending file instead of stacking a duplicate row for
        # every retry; confirming it once settles both forms. The
        # decoded content must match too: the same bytes chosen
        # under the other encoding decode to different text, and
        # reusing the first decoding would silently override the
        # encoding the user explicitly chose this time.
        held = conn.execute(
            "SELECT id FROM pending_imports WHERE kind=? AND "
            "content_hash=? AND content=? AND content<>'' "
            "ORDER BY id LIMIT 1",
            (kind, content_hash, text),
        ).fetchone()
        if held is not None:
            pending_id = held["id"]
        else:
            cur = conn.execute(
                "INSERT INTO pending_imports(kind,filename,content,"
                "created_date,content_hash,delimiter) VALUES(?,?,?,?,?,?)",
                (
                    kind,
                    filename,
                    text,
                    self.today_fn().isoformat(),
                    content_hash,
                    delimiter,
                ),
            )
            pending_id = cur.lastrowid
        body = (
            f"<h1>{esc(kind.title())} import — {esc(filename)}</h1>"
            "<div class='err'><b>0 imported.</b> "
            f"{len(errors)} error(s) found. "
            f"Delimiter: {delimiter_name}.</div><ul>"
            + "".join(f"<li>{esc(e)}</li>" for e in errors)
            + "</ul>"
        )
        if rows:
            valid_lines = ", ".join(str(r["line"]) for r in rows)
            error_lines = sorted(
                {
                    int(m.group(1))
                    for e in errors
                    for m in [re.match(r"Line (\d+):", e)]
                    if m
                }
            )
            row_error_lines = [n for n in error_lines if n > 1]
            consequences = []
            for e in errors:
                m = re.match(r"Line 1: unknown column\(s\): ([^—]+)—", e)
                if m:
                    consequences.append(
                        "the unknown column(s) "
                        + m.group(1).strip()
                        + " and their values will be discarded"
                    )
                elif e.startswith("Line 1: duplicated column"):
                    consequences.append(
                        "the duplicated column named above will be read once"
                    )
                elif e.startswith("Line 1:"):
                    consequences.append(
                        "the header problem named above stays as reported"
                    )
            if row_error_lines:
                consequences.append(
                    "lines "
                    + ", ".join(str(n) for n in row_error_lines)
                    + " will be skipped"
                )
            body += (
                f"<div class='card'><p>{len(rows)} row(s) are valid "
                f"(lines {valid_lines}). Fix the file and re-upload, "
                f"or import only the valid rows — " + "; ".join(consequences) + ".</p>"
                f"<form method='post' action='/import/confirm/{pending_id}'>"
                f"<button>Import only the {len(rows)} valid row(s)</button>"
                "</form></div>"
            )
        else:
            body += (
                "<p>No valid rows in this file. Fix the errors and upload it again.</p>"
            )
        body += "<p><a href='/import'>Back to import</a></p>"
        return self.html("Import errors", body)

    def import_confirm(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pending_id: str,
    ) -> Response:
        pending = conn.execute(
            "SELECT * FROM pending_imports WHERE id=?", (pending_id,)
        ).fetchone()
        if pending is None or not pending["content"]:
            return self.html(
                "Not found",
                f"<h1>Pending import #{esc(pending_id)} not found</h1>"
                "<p>Nothing was imported.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/import")
        already = store.applied_file(conn, pending["kind"], pending["content_hash"])
        if already is not None:
            conn.execute(
                "UPDATE pending_imports SET content='' WHERE id=?",
                (pending_id,),
            )
            return self.html(
                "Import rejected",
                "<div class='err'><b>This exact file was already applied</b> "
                f"as batch #{already['id']}. Rejected: 0 imported, "
                "totals unchanged.</div>",
            )
        rows, errors, delimiter = self._parse_import(
            conn, pending["kind"], pending["content"]
        )
        # Clear, never delete: the id stays taken, so a stale confirm
        # form can never land on a later upload reusing the id.
        conn.execute("UPDATE pending_imports SET content='' WHERE id=?", (pending_id,))
        if not rows:
            return self.html(
                "Import",
                self.errors_block(["No valid rows remained. 0 imported.", *errors]),
            )
        message, reversal = self._do_import(conn, pending["kind"], rows)
        batch = store.record_applied_file(
            conn,
            pending["kind"],
            pending["filename"],
            pending["content_hash"],
            len(rows),
            reversal,
            on=self.today_fn(),
        )
        delimiter_name = "semicolon (;)" if delimiter == ";" else "comma (,)"
        body = (
            f"<div class='ok'>{esc(message)} Batch #{batch}. "
            f"Delimiter: {delimiter_name}.</div>"
        )
        if errors:
            body += (
                "<p>Skipped lines, as reported:</p><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul>"
            )
        return self.html("Import", body + "<p><a href='/import'>Import</a></p>")
