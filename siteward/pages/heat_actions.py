"""Heat reading actions: bands, correction, withdraw/restore
and CSV export. Split from heat.py by job; HeatMixin
inherits this.

OSHA's heat guidance (water, rest, shade) is guidance, not
a federal heat standard setting a WBGT limit or work/rest
minutes (https://www.osha.gov/heat-exposure/water-rest-shade):
rest breaks lengthen as heat stress rises, and NIOSH and
ACGIH recommend work/rest cycles as a function of workload
and WBGT. The program holds no limit and no schedule; the
manager enters the bands from their own heat plan.
"""

import csv
import io
from decimal import Decimal, InvalidOperation

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


def heat_effective(reading: Row) -> Decimal:
    """WBGT as measured plus the clothing adjustment as
    entered; both are the manager's figures."""
    return Decimal(reading["wbgt"]) + Decimal(reading["clothing_adjustment"])


def heat_band_for(bands: list[Row], reading: Row) -> Row | None:
    """Highest live entered band for the reading's site and unit at
    or below its effective WBGT, or None below the lowest band."""
    effective = heat_effective(reading)
    best: Row | None = None
    for band in bands:
        if band["withdrawn"]:
            continue
        if band["site_id"] != reading["site_id"] or band["unit"] != reading["unit"]:
            continue
        threshold = Decimal(band["wbgt_at_least"])
        if threshold <= effective and (
            best is None or threshold > Decimal(best["wbgt_at_least"])
        ):
            best = band
    return best


def heat_status(reading: Row) -> str:
    return "withdrawn" if reading["withdrawn"] else "recorded"


def parse_heat_number(
    field: str, value: str, *, nonnegative: bool = False
) -> tuple[Decimal | None, str]:
    if not value:
        return None, f"{field} is empty; enter it — it is never filled in for you."
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None, f"{field} '{value}' is not a number; enter it as measured."
    digits = len(value.replace(".", "").replace("-", "").lstrip("0"))
    if not number.is_finite() or digits > 18 or (nonnegative and number < 0):
        return None, (
            f"{field} '{value}' is not a number that can be shown; "
            "enter it as measured."
        )
    return number, ""


def parse_heat_minutes(field: str, value: str) -> tuple[int | None, str]:
    if not value:
        return None, f"{field} is empty; enter it — it is never filled in for you."
    if not value.isascii() or not value.isdigit() or len(value) > 2:
        return None, (
            f"{field} '{value}' is not a whole number of minutes "
            "in the hour; enter it as your schedule states."
        )
    return int(value), ""


class HeatActionsMixin(PageMixin):
    # HeatMixin provides these; declared for the type checker.
    def _heat_readings(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _heat_band_for(self, conn: Connection, reading: Row) -> Row | None:
        raise NotImplementedError

    def _heat_refusal(self, errors: list[str]) -> Response:
        raise NotImplementedError

    def _heat_site_error(self, conn: Connection, site_id: str) -> str:
        if not site_id:
            return "site_id is empty; choose the site."
        site = None
        if site_id.isascii() and site_id.isdigit() and len(site_id) <= 18:
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            return f"site_id '{site_id}' is not a recorded site."
        return ""

    @staticmethod
    def _heat_unit_error(unit: str) -> str:
        if unit in ("C", "F"):
            return ""
        return (
            f"unit '{unit}' is not C or F; enter the unit the "
            "meter and the schedule use."
        )

    def _heat_create_band(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "band_id",
            "site_id",
            "wbgt_at_least",
            "unit",
            "work_minutes",
            "rest_minutes",
            "action",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("band_id", "action")
            if not values[k]
        ]
        site_error = self._heat_site_error(conn, values["site_id"])
        if site_error:
            errors.append(site_error)
        unit_error = self._heat_unit_error(values["unit"])
        if unit_error:
            errors.append(unit_error)
        threshold, err = parse_heat_number("wbgt_at_least", values["wbgt_at_least"])
        if err:
            errors.append(err)
        work, err = parse_heat_minutes("work_minutes", values["work_minutes"])
        if err:
            errors.append(err)
        rest, err = parse_heat_minutes("rest_minutes", values["rest_minutes"])
        if err:
            errors.append(err)
        if work is not None and rest is not None and work + rest != 60:
            errors.append(
                f"work_minutes {work} and rest_minutes {rest} add to "
                f"{work + rest}, not 60; a band divides the hour, so "
                "the two must add to 60."
            )
        if values["band_id"]:
            existing = conn.execute(
                "SELECT band_id FROM heat_bands WHERE lower(band_id)=lower(?)",
                (values["band_id"],),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"Band ID '{existing['band_id']}' is already "
                    "recorded; the same band is not recorded twice."
                )
        if threshold is not None and not site_error and not unit_error:
            live = conn.execute(
                "SELECT band_id, wbgt_at_least FROM heat_bands WHERE "
                "site_id=? AND unit=? AND withdrawn=0",
                (int(values["site_id"]), values["unit"]),
            ).fetchall()
            for row in live:
                if Decimal(row["wbgt_at_least"]) == threshold:
                    errors.append(
                        f"This site already has a live band "
                        f"({row['band_id']}) at WBGT {values['unit']} "
                        f"{row['wbgt_at_least']} or above; one schedule "
                        "per threshold, so a reading is never counted "
                        "under two bands."
                    )
        if errors or threshold is None or work is None or rest is None:
            return self._heat_refusal(errors)
        conn.execute(
            "INSERT INTO heat_bands(band_id, site_id, wbgt_at_least, "
            "unit, work_minutes, rest_minutes, action) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                values["band_id"],
                int(values["site_id"]),
                str(threshold),
                values["unit"],
                work,
                rest,
                values["action"],
            ),
        )
        return self.redirect("/heat")

    def _heat_create_reading(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "reading_id",
            "site_id",
            "area",
            "measured_at",
            "wbgt",
            "unit",
            "workload",
            "clothing_adjustment",
            "measured_by",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("reading_id", "area", "measured_at", "workload", "measured_by")
            if not values[k]
        ]
        site_error = self._heat_site_error(conn, values["site_id"])
        if site_error:
            errors.append(site_error)
        unit_error = self._heat_unit_error(values["unit"])
        if unit_error:
            errors.append(unit_error)
        wbgt, err = parse_heat_number("wbgt", values["wbgt"])
        if err:
            errors.append(err)
        adjustment, err = parse_heat_number(
            "clothing_adjustment", values["clothing_adjustment"], nonnegative=True
        )
        if err:
            errors.append(err)
        if values["measured_at"] and not self._heat_moment_ok(values["measured_at"]):
            errors.append(
                f"measured_at '{values['measured_at']}' is not a valid "
                "YYYY-MM-DD HH:MM moment."
            )
        if values["reading_id"]:
            existing = conn.execute(
                "SELECT reading_id FROM heat_readings WHERE lower(reading_id)=lower(?)",
                (values["reading_id"],),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"Reading ID '{existing['reading_id']}' is already "
                    "recorded; the same reading is not recorded twice."
                )
        if errors or wbgt is None or adjustment is None:
            return self._heat_refusal(errors)
        cur = conn.execute(
            "INSERT INTO heat_readings(reading_id, site_id, area, "
            "measured_at, wbgt, unit, workload, clothing_adjustment, "
            "measured_by, notes) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                values["reading_id"],
                int(values["site_id"]),
                values["area"],
                values["measured_at"],
                str(wbgt),
                values["unit"],
                values["workload"],
                str(adjustment),
                values["measured_by"],
                values["notes"],
            ),
        )
        return self.redirect(f"/heat/{cur.lastrowid}")

    @staticmethod
    def _heat_moment_ok(value: str) -> bool:
        from datetime import datetime

        try:
            datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError:
            return False
        return True

    def _heat_band_action(self, conn: Connection, f: Fields, form: str) -> Response:
        pk = f.get("band_pk", "").strip()
        band = None
        if pk.isascii() and pk.isdigit() and len(pk) <= 18:
            band = conn.execute("SELECT * FROM heat_bands WHERE id=?", (pk,)).fetchone()
        if band is None:
            return self._heat_refusal([f"band_pk '{pk}' is not a recorded band."])
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("reason", "actor", "event_date")
            if not f.get(k, "").strip()
        ]
        event_date = f.get("event_date", "").strip()
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if form == "band_withdraw" and band["withdrawn"]:
            errors.append(f"Band {band['band_id']} is already withdrawn.")
        if form == "band_restore" and not band["withdrawn"]:
            errors.append(f"Band {band['band_id']} is not withdrawn.")
        if form == "band_restore" and band["withdrawn"]:
            live = conn.execute(
                "SELECT band_id, wbgt_at_least FROM heat_bands WHERE "
                "site_id=? AND unit=? AND withdrawn=0 AND id<>?",
                (band["site_id"], band["unit"], band["id"]),
            ).fetchall()
            for row in live:
                if Decimal(row["wbgt_at_least"]) == Decimal(band["wbgt_at_least"]):
                    errors.append(
                        f"Band {row['band_id']} already stands at this "
                        "threshold; restoring would count a reading "
                        "under two bands."
                    )
        if errors:
            return self._heat_refusal(errors)
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        if form == "band_withdraw":
            conn.execute(
                "UPDATE heat_bands SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", band["id"]),
            )
        else:
            conn.execute(
                "UPDATE heat_bands SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (band["id"],),
            )
        return self.redirect("/heat")

    def _heat_reading_action(
        self, conn: Connection, reading: Row, f: Fields
    ) -> Response:
        form = f.get("form", "")
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("reason", "actor", "event_date")
            if not f.get(k, "").strip()
        ]
        event_date = f.get("event_date", "").strip()
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if form == "correct":
            if reading["withdrawn"]:
                errors.append(
                    f"Reading {reading['reading_id']} is withdrawn; "
                    "restore it before correcting it."
                )
            wbgt, err = parse_heat_number("wbgt", f.get("wbgt", "").strip())
            if err:
                errors.append(err)
            adjustment, err = parse_heat_number(
                "clothing_adjustment",
                f.get("clothing_adjustment", "").strip(),
                nonnegative=True,
            )
            if err:
                errors.append(err)
            if errors or wbgt is None or adjustment is None:
                return self._heat_refusal(errors)
            note = (
                f"wbgt {reading['wbgt']} -> {wbgt}, "
                f"clothing_adjustment {reading['clothing_adjustment']} "
                f"-> {adjustment} on {event_date} by "
                f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
            )
            if reading["correction_note"]:
                note = reading["correction_note"] + "; " + note
            conn.execute(
                "UPDATE heat_readings SET wbgt=?, clothing_adjustment=?, "
                "correction_note=? WHERE id=?",
                (str(wbgt), str(adjustment), note, reading["id"]),
            )
            return self.redirect(f"/heat/{reading['id']}")
        if form in ("withdraw", "restore"):
            if form == "withdraw" and reading["withdrawn"]:
                errors.append(f"Reading {reading['reading_id']} is already withdrawn.")
            if form == "restore" and not reading["withdrawn"]:
                errors.append(f"Reading {reading['reading_id']} is not withdrawn.")
            if errors:
                return self._heat_refusal(errors)
            reason = f.get("reason", "").strip()
            actor = f.get("actor", "").strip()
            if form == "withdraw":
                conn.execute(
                    "UPDATE heat_readings SET withdrawn=1, "
                    "withdraw_reason=? WHERE id=?",
                    (f"{reason} ({actor}, {event_date})", reading["id"]),
                )
            else:
                conn.execute(
                    "UPDATE heat_readings SET withdrawn=0, "
                    "withdraw_reason='' WHERE id=?",
                    (reading["id"],),
                )
            return self.redirect(f"/heat/{reading['id']}")
        return self._heat_refusal([f"Unknown form '{esc(form)}'."])

    def heat_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "reading_id",
                "site",
                "area",
                "measured_at",
                "wbgt",
                "unit",
                "workload",
                "clothing_adjustment",
                "effective_wbgt",
                "band_id",
                "work_minutes",
                "rest_minutes",
                "action",
                "measured_by",
                "status",
            ]
        )
        for reading in self._heat_readings(conn):
            band = self._heat_band_for(conn, reading)
            writer.writerow(
                [
                    csv_cell(reading["reading_id"]),
                    csv_cell(reading["site_name"]),
                    csv_cell(reading["area"]),
                    csv_cell(reading["measured_at"]),
                    csv_cell(reading["wbgt"]),
                    csv_cell(reading["unit"]),
                    csv_cell(reading["workload"]),
                    csv_cell(reading["clothing_adjustment"]),
                    str(heat_effective(reading)),
                    csv_cell(band["band_id"]) if band else "below lowest band entered",
                    str(band["work_minutes"]) if band else "",
                    str(band["rest_minutes"]) if band else "",
                    csv_cell(band["action"]) if band else "",
                    csv_cell(reading["measured_by"]),
                    heat_status(reading),
                ]
            )
        return self.download("heat.csv", out.getvalue())
