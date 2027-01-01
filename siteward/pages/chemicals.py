"""Chemical inventory and safety data sheets (29 CFR 1910.1200).

The written hazard communication program lists the hazardous
chemicals known to be present, using a product identifier referenced
on the safety data sheet, for the whole workplace or by work area
(1910.1200(e)(1)(i)); the employer has an SDS in the workplace for
each hazardous chemical used (1910.1200(g)(1)), readily accessible
to employees in their work areas during each work shift
(1910.1200(g)(8)). This screen is that list, per site and work area,
with the SDS file itself attached per substance. A present chemical
with no SDS file on record is flagged as a named gap, never shown
as covered. Quantities, units, storage places and hazard wording
are copied by the manager from the container and the SDS; no rule
in 1910.1200 sets them, so the program invents none.
"""

from .chemicals_common import (
    COLUMNS,
    chemical_errors,
    expiry_error,
    valid_date,
)
from .chemicals_import import ChemicalsImportMixin
from .chemicals_remove import ChemicalsRemoveMixin
from .common import Connection, Fields, Files, Response, Row, esc
from .common import written_id_value as site_id_value


class ChemicalsMixin(ChemicalsImportMixin, ChemicalsRemoveMixin):
    def chemicals(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._chemical_create(conn, f, files)
        rows = conn.execute(
            "SELECT c.*, s.name AS site_name FROM chemicals c"
            " JOIN sites s ON s.id=c.site_id"
            " ORDER BY s.name, c.product_identifier"
        ).fetchall()
        present = [r for r in rows if r["status"] == "present"]
        on_file = [r for r in present if r["sds_data"] is not None]
        missing = [r for r in present if r["sds_data"] is None]
        body = (
            "<h1>Chemicals &amp; safety data sheets</h1>"
            "<p>The list of hazardous chemicals present, by site and "
            "work area, using the product identifier on the safety "
            "data sheet (29 CFR 1910.1200(e)(1)(i)), with an SDS on "
            "record for each chemical used (1910.1200(g)(1)), "
            "readily accessible in the work area during each shift "
            "(1910.1200(g)(8)). A present chemical with no SDS file "
            "attached is a gap to close, shown by name below.</p>"
            f"<div class='card'><b>Present: {len(present)}</b> · "
            f"SDS on file: {len(on_file)} · "
            f"<b>SDS missing: {len(missing)}</b>"
            + (
                " — " + ", ".join(esc(r["product_identifier"]) for r in missing)
                if missing
                else ""
            )
            + "</div>"
        )
        body += self._chemical_table(rows)
        body += (
            "<form method='post' class='card' enctype='multipart/form-data'>"
            "<h2>Register a chemical</h2>"
            "<label>Site</label><select name='site_id' required>"
            "<option value=''>— choose —</option>"
            + self.site_options(conn)
            + "</select>"
            + "".join(
                f"<label>{label}</label><input name='{name}'>"
                for name, label in [
                    ("product_identifier", "Product identifier (as on the SDS)"),
                    ("manufacturer", "Manufacturer / supplier (as on the SDS)"),
                    ("hazard_wording", "Hazard wording (copied from the SDS)"),
                    ("work_area", "Work area / storage place"),
                    ("quantity", "Quantity present"),
                    ("unit", "Unit (as you count it: L, kg, drums…)"),
                    ("sds_revision_date", "SDS revision date (YYYY-MM-DD)"),
                    ("sds_accessible_at", "Where the SDS is accessible"),
                    (
                        "container_expiry_date",
                        "Container expiry date as printed (YYYY-MM-DD, if any)",
                    ),
                ]
            )
            + "<label>SDS file</label><input type='file' name='sds_file'>"
            "<button>Register</button></form>"
        )
        body += (
            "<div class='card'><h2>Import chemical inventory CSV</h2>"
            "<p>Columns: " + ", ".join(COLUMNS) + ". Imported rows "
            "carry no SDS file, so each shows as SDS missing until "
            "its file is attached. Any error imports 0 rows.</p>"
            "<form method='post' action='/chemicals/import' "
            "enctype='multipart/form-data'>"
            "<label>Encoding</label><select name='encoding' required>"
            "<option value=''>— choose —</option>"
            "<option value='utf-8'>UTF-8</option>"
            "<option value='windows-1256'>Windows-1256</option></select>"
            "<label>File</label><input type='file' name='file' required>"
            "<button>Import</button></form>"
            "<p><a href='/chemicals.csv'>Export inventory CSV</a></p></div>"
        )
        return self.html("Chemicals", body)

    def _chemical_table(self, rows: list[Row]) -> str:
        if not rows:
            return "<div class='card'>No chemicals registered yet.</div>"
        out = (
            "<table><tr><th>Product identifier</th><th>Site / work area</th>"
            "<th>Manufacturer</th><th>Hazard wording</th><th>Quantity</th>"
            "<th>SDS</th><th>Status</th><th></th></tr>"
        )
        for r in rows:
            if r["sds_data"] is not None:
                sds = (
                    f"<a href='/chemicals/{r['id']}/sds'>"
                    f"{esc(r['sds_filename'])}</a>"
                    + (
                        f"<br>revised {esc(r['sds_revision_date'])}"
                        if r["sds_revision_date"]
                        else ""
                    )
                    + (
                        f"<br>accessible: {esc(r['sds_accessible_at'])}"
                        if r["sds_accessible_at"]
                        else ""
                    )
                )
            elif r["status"] == "present":
                sds = "<span class='overdue'>SDS missing</span>"
            else:
                sds = "no SDS file"
            attach = (
                f"<form method='post' action='/chemicals/{r['id']}/sds' "
                "enctype='multipart/form-data'>"
                "<input type='file' name='sds_file' required>"
                "<input name='sds_revision_date' "
                "placeholder='SDS revision YYYY-MM-DD'>"
                "<button>Attach SDS</button></form>"
            )
            if r["status"] == "present":
                move = (
                    f"<form method='post' action='/chemicals/{r['id']}/correct'>"
                    + "".join(
                        f"<input name='{name}' value='{esc(r[name])}' "
                        f"placeholder='{name}'>"
                        for name in (
                            "product_identifier",
                            "manufacturer",
                            "hazard_wording",
                            "work_area",
                            "quantity",
                            "unit",
                            "sds_revision_date",
                            "sds_accessible_at",
                            "container_expiry_date",
                        )
                    )
                    + "<input name='reason' placeholder='correction reason'>"
                    "<button>Correct</button></form>"
                    f"<form method='post' action='/chemicals/{r['id']}/remove'>"
                    "<input name='removed_date' placeholder='removed YYYY-MM-DD'>"
                    "<input name='reason' placeholder='reason'>"
                    "<button>Remove from site</button></form>"
                )
            else:
                move = (
                    f"removed {esc(r['removed_date'])}: {esc(r['removed_reason'])}"
                    f"<form method='post' action='/chemicals/{r['id']}/correct'>"
                    + "".join(
                        f"<input name='{name}' value='{esc(r[name])}' "
                        f"placeholder='{name}'>"
                        for name in (
                            "product_identifier",
                            "manufacturer",
                            "hazard_wording",
                            "work_area",
                            "quantity",
                            "unit",
                            "sds_accessible_at",
                            "container_expiry_date",
                        )
                    )
                    + "<input name='reason' placeholder='correction reason'>"
                    "<button>Correct</button></form>"
                    f"<form method='post' action='/chemicals/{r['id']}/restore'>"
                    "<button>Restore</button></form>"
                )
            out += (
                f"<tr><td>{esc(r['product_identifier'])}</td>"
                f"<td>{esc(r['site_name'])}<br>{esc(r['work_area'])}</td>"
                f"<td>{esc(r['manufacturer'])}</td>"
                f"<td>{esc(r['hazard_wording'])}</td>"
                f"<td>{esc(r['quantity'])} {esc(r['unit'])}"
                + (
                    f"<br>container expiry {esc(r['container_expiry_date'])}"
                    if r["container_expiry_date"]
                    else ""
                )
                + "</td>"
                f"<td>{sds}{attach}</td><td>{esc(r['status'])}"
                + (
                    f"<br>correction: {esc(r['correction_note'])}"
                    if r["correction_note"]
                    else ""
                )
                + "</td>"
                f"<td>{move}</td></tr>"
            )
        return out + "</table>"

    def _chemical_create(self, conn: Connection, f: Fields, files: Files) -> Response:
        values = {name: (f.get(name) or "").strip() for name in COLUMNS[1:]}
        errors = chemical_errors(
            conn, (f.get("site_id") or "").strip(), values, self.today_fn()
        )
        expiry = (f.get("container_expiry_date") or "").strip()
        xerr = expiry_error(expiry)
        if xerr:
            errors.append(xerr)
        upload = files.get("sds_file")
        if upload is not None and not upload[2]:
            errors.append("the SDS file is empty; attach the SDS itself")
        if errors:
            return self.html(
                "Chemicals",
                "<h1>Chemicals</h1><div class='err'><p>Nothing was saved:</p><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul></div><p><a href='/chemicals'>Back</a></p>",
                "400 Bad Request",
            )
        cur = conn.execute(
            "INSERT INTO chemicals (site_id, product_identifier, manufacturer,"
            " hazard_wording, work_area, quantity, unit, sds_revision_date,"
            " sds_accessible_at, sds_filename, sds_content_type, sds_data,"
            " container_expiry_date)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                site_id_value((f.get("site_id") or "").strip()),
                values["product_identifier"],
                values["manufacturer"],
                values["hazard_wording"],
                values["work_area"],
                values["quantity"],
                values["unit"],
                values["sds_revision_date"],
                values["sds_accessible_at"],
                upload[0] if upload else "",
                upload[1] if upload else "",
                upload[2] if upload else None,
                expiry,
            ),
        )
        conn.execute(
            "INSERT INTO audit_log (entity, entity_id, event, detail, event_date)"
            " VALUES ('chemical', ?, 'registered', ?, ?)",
            (
                str(cur.lastrowid),
                values["product_identifier"],
                self.today_fn().isoformat(),
            ),
        )
        conn.commit()
        return self.redirect("/chemicals")

    def chemical_sds(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        chemical_id: str,
    ) -> Response:
        row = conn.execute(
            "SELECT * FROM chemicals WHERE id=?", (int(chemical_id),)
        ).fetchone()
        if row is None:
            return self.html("Not found", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            upload = files.get("sds_file")
            rev = (f.get("sds_revision_date") or "").strip()
            errors = []
            if upload is None or not upload[2]:
                errors.append("attach the SDS file itself; it was empty or missing")
            if rev and not valid_date(rev):
                errors.append(f"SDS revision date {rev!r} is not YYYY-MM-DD")
            future = self.future_event_date_error(rev, "SDS revision date")
            if future:
                errors.append(future)
            recorded_rev = str(row["sds_revision_date"] or "")
            if recorded_rev:
                # The recorded revision binds whether or not its
                # file has arrived yet: a chemical registered or
                # imported with the current revision typed, file
                # to follow, must not have the gap closed by an
                # older sheet from a drawer, or by an undated file
                # standing under the typed newer date.
                if not rev:
                    errors.append(
                        "write the revision date of the new SDS; the "
                        f"revision on record is {recorded_rev} and a "
                        "sheet without a date cannot be told to be "
                        "that revision or a newer one"
                    )
                elif valid_date(rev) and rev < recorded_rev:
                    errors.append(
                        f"SDS revision {rev} is older than the revision "
                        f"on record {recorded_rev}; the current "
                        "revision stands, nothing was saved"
                    )
            if errors:
                return self.html(
                    "Chemicals",
                    "<h1>Chemicals</h1><div class='err'><p>Nothing was saved:</p>"
                    "<ul>"
                    + "".join(f"<li>{esc(e)}</li>" for e in errors)
                    + "</ul></div><p><a href='/chemicals'>Back</a></p>",
                    "400 Bad Request",
                )
            assert upload is not None
            conn.execute(
                "UPDATE chemicals SET sds_filename=?, sds_content_type=?,"
                " sds_data=?, sds_revision_date=CASE WHEN ?<>'' THEN ?"
                " ELSE sds_revision_date END WHERE id=?",
                (upload[0], upload[1], upload[2], rev, rev, row["id"]),
            )
            detail = upload[0] + (f" revised {rev}" if rev else "")
            if row["sds_data"] is not None:
                detail += f" replaces {row['sds_filename'] or 'unnamed file'}" + (
                    f" revised {recorded_rev}" if recorded_rev else ""
                )
            conn.execute(
                "INSERT INTO audit_log (entity, entity_id, event, detail,"
                " event_date) VALUES ('chemical', ?, 'sds_attached', ?, ?)",
                (str(row["id"]), detail, self.today_fn().isoformat()),
            )
            conn.commit()
            return self.redirect("/chemicals")
        if row["sds_data"] is None:
            return self.html(
                "Chemicals",
                f"<h1>No SDS on record</h1><p>{esc(row['product_identifier'])} "
                "has no SDS file attached yet; that gap is shown on the "
                "<a href='/chemicals'>chemicals list</a>.</p>",
                "404 Not Found",
            )
        filename = row["sds_filename"] or "sds"
        return (
            "200 OK",
            [
                ("Content-Type", "application/octet-stream"),
                (
                    "Content-Disposition",
                    f'attachment; filename="{filename.replace(chr(34), "")}"',
                ),
            ],
            bytes(row["sds_data"]),
        )
