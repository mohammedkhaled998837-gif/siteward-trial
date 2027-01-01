"""Exposure monitoring register pages.

The safety manager records a sample for silica, noise, or any
agent they name, with the measured value and the limit they enter
from the standard they cite — e.g. the silica PEL in
29 CFR 1926.1153 (https://www.ecfr.gov/current/title-29/section-1926.1153)
or noise in 29 CFR 1926.52 (https://www.ecfr.gov/current/title-29/section-1926.52).
program holds no limit of its own and preselects none: it only
divides the measured value by the entered limit, flags a sample
over that limit, and converts an exceedance into exactly one
corrective action, linked both ways.
"""

from decimal import Decimal
from typing import cast

from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row, esc
from .exposure_detail import ExposureDetailMixin, _number
from .exposure_io import (
    IMPORT_COLUMNS,
    ExposureIoMixin,
    _correction_notes,
    _percent,
    _status,
)

FIELDS = [c for c in IMPORT_COLUMNS if c != "site"]


class ExposureMixin(ExposureIoMixin, ExposureDetailMixin):
    def _sample_errors(
        self, conn: Connection, values: dict[str, str], *, with_id: bool
    ) -> list[str]:
        errors: list[str] = []
        if with_id:
            if not values["sample_id"]:
                errors.append("sample_id is empty; it is the sample's identity.")
            else:
                # The same ID respelled (case, spacing) is the same
                # sample: identity comparison, naming the standing
                # spelling, never a second record splitting history.
                standing = next(
                    (
                        str(row[0])
                        for row in conn.execute(
                            "SELECT sample_id FROM exposure_samples ORDER BY id"
                        )
                        if identity_key(str(row[0]))
                        == identity_key(values["sample_id"])
                    ),
                    None,
                )
                if standing is not None:
                    errors.append(
                        f"Sample ID '{standing}' is already recorded; "
                        "the same sample is never recorded twice. "
                        "Nothing was saved."
                    )
        for key in (
            "agent",
            "task_area",
            "sampled_by",
            "worker_or_area",
            "unit",
            "limit_basis",
            "averaging_period",
        ):
            if not values[key]:
                errors.append(f"{key} is empty; enter it — it is never filled in.")
        site = None
        if not values["site_id"]:
            errors.append("Choose a site.")
        else:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (values["site_id"],)
            ).fetchone()
            if site is None:
                errors.append(
                    f"Site #{values['site_id']} does not exist — choose an "
                    "existing site. Nothing was saved."
                )
        if not values["sampled_date"]:
            errors.append("sampled_date is empty; enter it.")
        elif not self.valid_date(values["sampled_date"]):
            errors.append(
                f"sampled_date '{values['sampled_date']}' is not a valid "
                "YYYY-MM-DD date."
            )
        elif values["sampled_date"] > self.today_fn().isoformat():
            # A sample records a measurement already taken: dated
            # after today (one day late is the usual typo) it counts
            # as a live result before anyone sampled anything.
            errors.append(
                f"sampled_date {values['sampled_date']} is after today "
                f"{self.today_fn().isoformat()}; a sample is recorded "
                "after it is taken, so enter the date it was sampled. "
                "Nothing was saved."
            )
        elif site is not None:
            problem = self.lifecycle_error(site, values["sampled_date"], "sample")
            if problem:
                errors.append(problem)
        for key in ("measured_value", "limit_value"):
            if not values[key]:
                errors.append(
                    f"{key} is empty; enter it — no value or limit is "
                    "ever filled in for you."
                )
            elif _number(values[key]) is None:
                errors.append(
                    f"{key} '{values[key]}' is not a positive number; "
                    "enter the value as measured, or the limit from "
                    "the standard you cite."
                )
        if (
            site is not None
            and self.valid_date(values["sampled_date"])
            and _number(values["measured_value"]) is not None
            and _number(values["limit_value"]) is not None
        ):
            # The identical live sample resubmitted under a new id
            # is the same measurement entered twice: it would
            # double the live and over-limit counts. A withdrawn
            # sample does not block re-recording.
            text_keys = (
                "agent",
                "task_area",
                "sampled_by",
                "worker_or_area",
                "unit",
                "limit_basis",
                "averaging_period",
                "notes",
            )
            for other in conn.execute(
                "SELECT * FROM exposure_samples WHERE site_id=? "
                "AND sampled_date=? AND withdrawn=0 ORDER BY id",
                (site["id"], values["sampled_date"]),
            ):
                if identity_key(str(other["sample_id"])) == identity_key(
                    values["sample_id"]
                ):
                    continue
                if (
                    all(
                        identity_key(str(other[key])) == identity_key(values[key])
                        for key in text_keys
                    )
                    and Decimal(str(other["measured_value"]))
                    == Decimal(values["measured_value"])
                    and Decimal(str(other["limit_value"]))
                    == Decimal(values["limit_value"])
                ):
                    errors.append(
                        f"This sample is already recorded as "
                        f"{other['sample_id']} with the same site, agent, "
                        f"date, measured value and limit; the same "
                        f"measurement is never recorded twice. "
                        f"Nothing was saved."
                    )
                    break
        return errors

    def _insert(self, conn: Connection, values: dict[str, str]) -> int:
        cur = conn.execute(
            "INSERT INTO exposure_samples(sample_id, site_id, agent, "
            "task_area, sampled_date, sampled_by, worker_or_area, "
            "measured_value, unit, limit_value, limit_basis, "
            "averaging_period, notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                values["sample_id"],
                int(values["site_id"]),
                values["agent"],
                values["task_area"],
                values["sampled_date"],
                values["sampled_by"],
                values["worker_or_area"],
                values["measured_value"],
                values["unit"],
                values["limit_value"],
                values["limit_basis"],
                values["averaging_period"],
                values["notes"],
            ),
        )
        return int(cur.lastrowid or 0)

    # -- list + create --------------------------------------------------
    def exposure(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            values = {k: f.get(k, "").strip() for k in [*FIELDS, "site_id"]}
            errors = self._sample_errors(conn, values, with_id=True)
            if errors:
                return self.html(
                    "Exposure monitoring",
                    self.errors_block(errors)
                    + "<p><a href='/exposure'>Exposure monitoring</a></p>",
                    "400 Bad Request",
                )
            pk = self._insert(conn, values)
            return self.redirect(f"/exposure/{pk}")
        rows = cast(
            list[Row],
            conn.execute(
                "SELECT e.*, s.name AS site_name, a.title AS action_title, "
                "a.status AS action_status FROM exposure_samples e "
                "JOIN sites s ON s.id=e.site_id "
                "LEFT JOIN actions a ON a.id=e.action_id "
                "ORDER BY e.sampled_date DESC, e.id DESC"
            ).fetchall(),
        )
        live = [r for r in rows if not r["withdrawn"]]
        counts = {
            name: sum(1 for r in live if _status(r) == name)
            for name in ("over limit", "at limit", "under limit")
        }
        notes_by_pk = _correction_notes(conn)
        rows_html = "".join(
            f"<tr><td><a href='/exposure/{r['id']}'>{esc(r['sample_id'])}</a></td>"
            f"<td>{esc(r['site_name'])}</td><td>{esc(r['agent'])}</td>"
            f"<td>{esc(r['task_area'])}</td><td>{esc(r['sampled_date'])}</td>"
            f"<td>{esc(r['measured_value'])} {esc(r['unit'])} of "
            f"{esc(r['limit_value'])} {esc(r['unit'])}</td>"
            f"<td>{_percent(r)}% of limit</td>"
            f"<td><b>{_status(r)}</b>"
            + (
                f"<br>{esc(notes_by_pk[int(r['id'])])}"
                if int(r["id"]) in notes_by_pk
                else ""
            )
            + "</td>"
            f"<td>{esc(r['action_title'] or '')}"
            + (f" ({esc(r['action_status'])})" if r["action_id"] else "")
            + "</td></tr>"
            for r in rows
        )
        inputs = "".join(
            f"<label>{k}</label><input name='{k}'>"
            for k in (
                "sample_id",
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
            )
        )
        body = (
            "<h1>Exposure monitoring</h1>"
            "<p>Each sample carries the measured value and the limit "
            "you enter from the standard you cite; the program holds "
            "no limit of its own. A sample over its entered limit "
            "converts into one corrective action.</p>"
            f"<div class='card'><b>Live samples: {len(live)}</b> · "
            f"over limit: {counts['over limit']} · "
            f"at limit: {counts['at limit']} · "
            f"under limit: {counts['under limit']}</div>"
            "<p><a href='/exposure.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Record sample</h2>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            + inputs
            + "<button>Record sample</button></form>"
            "<form method='post' action='/exposure/import' "
            "enctype='multipart/form-data' class='card'>"
            "<h2>Import lab CSV</h2><p>Columns: "
            + ", ".join(IMPORT_COLUMNS)
            + "</p><label>Encoding</label><select name='encoding'>"
            "<option value=''>— choose —</option>"
            "<option value='utf-8'>UTF-8</option>"
            "<option value='windows-1256'>Windows-1256</option></select>"
            "<label>File</label><input type='file' name='file'>"
            "<button>Import</button></form>"
            "<table><tr><th>Sample</th><th>Site</th><th>Agent</th>"
            "<th>Task / area</th><th>Date</th><th>Measured of limit</th>"
            "<th>Percent</th><th>Status</th><th>Action</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Exposure monitoring", body)
