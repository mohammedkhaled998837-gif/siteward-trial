"""Heat reading actions and CSV, split from heat_actions.py move-only."""

import csv
import io
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
)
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


class HeatReadingActionsMixin(PageMixin):
    if TYPE_CHECKING:

        def _heat_band_for(self, conn: Connection, reading: Row) -> Row | None: ...
        @staticmethod
        def _heat_moment_ok(value: str) -> bool: ...
        def _heat_readings(self, conn: Connection) -> list[Row]: ...
        def _heat_refusal(self, errors: list[str]) -> Response: ...
        @staticmethod
        def _identical_standing_heat_reading(
            conn: Connection,
            site_id: int,
            measured_at: str,
            text: dict[str, str],
            wbgt: Decimal,
            adjustment: Decimal,
            exclude_id: int | None = None,
            skip_reading_id: str = "",
        ) -> Row | None: ...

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
        future = self.future_event_date_error(event_date)
        if future:
            errors.append(future)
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
            # Absent from an old form keeps the standing name; a
            # blank posted name is refused, never silently kept.
            measured_by = (
                f.get("measured_by", "").strip()
                if "measured_by" in f
                else reading["measured_by"]
            )
            if not measured_by:
                errors.append(
                    "measured_by is empty; enter it — it is never filled in for you."
                )
            # A mistyped moment is correctable on the same screen,
            # under the same rules as recording: strict moment,
            # not after today, inside the site's life. Absent
            # from an old form keeps the recorded moment; a blank
            # posted moment is refused, never silently kept.
            measured_at = (
                f.get("measured_at", "").strip()
                if "measured_at" in f
                else str(reading["measured_at"])
            )
            if not measured_at:
                errors.append(
                    "measured_at is empty; enter it — it is never filled in for you."
                )
            elif not self._heat_moment_ok(measured_at):
                errors.append(
                    f"measured_at '{measured_at}' is not a valid "
                    "YYYY-MM-DD HH:MM moment."
                )
            else:
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (reading["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(site, measured_at[:10], "heat reading")
                if problem:
                    errors.append(problem)
                if measured_at[:10] > self.today_fn().isoformat():
                    errors.append(
                        f"measured_at {measured_at} is after today "
                        f"{self.today_fn().isoformat()}; a reading is "
                        "recorded after it is measured — nothing was saved."
                    )
            if (
                not errors
                and wbgt is not None
                and adjustment is not None
                and wbgt == Decimal(str(reading["wbgt"]))
                and adjustment == Decimal(str(reading["clothing_adjustment"]))
                and measured_by == reading["measured_by"]
                and measured_at == str(reading["measured_at"])
            ):
                errors.append(
                    f"Reading {reading['reading_id']} already stands "
                    "with these values; a correction that changes "
                    "nothing is refused — nothing was saved."
                )
            if not errors and wbgt is not None and adjustment is not None:
                # A correction must not turn this reading into a
                # second copy of a standing one: the same
                # measurement is never recorded twice, at the
                # correction door as at recording.
                other = self._identical_standing_heat_reading(
                    conn,
                    int(reading["site_id"]),
                    measured_at,
                    {
                        "area": str(reading["area"]),
                        "unit": str(reading["unit"]),
                        "workload": str(reading["workload"]),
                        "measured_by": measured_by,
                        "notes": str(reading["notes"] or ""),
                    },
                    wbgt,
                    adjustment,
                    exclude_id=int(reading["id"]),
                )
                if other is not None:
                    errors.append(
                        f"Correcting {reading['reading_id']} would make "
                        f"it identical to standing reading "
                        f"{other['reading_id']} (same site, area, moment, "
                        "WBGT, clothing adjustment and measurer); the "
                        "same measurement is never recorded twice, so "
                        f"{reading['reading_id']} stands as recorded. "
                        "Nothing was saved."
                    )
            if errors or wbgt is None or adjustment is None:
                return self._heat_refusal(errors)
            note = (
                f"wbgt {reading['wbgt']} -> {wbgt}, "
                f"clothing_adjustment {reading['clothing_adjustment']} "
                f"-> {adjustment}"
            )
            if measured_by != reading["measured_by"]:
                note += f", measured_by {reading['measured_by']} -> {measured_by}"
            if measured_at != str(reading["measured_at"]):
                note += f", measured_at {reading['measured_at']} -> {measured_at}"
            note += (
                f" on {event_date} by "
                f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
            )
            if reading["correction_note"]:
                note = reading["correction_note"] + "; " + note
            conn.execute(
                "UPDATE heat_readings SET wbgt=?, clothing_adjustment=?, "
                "measured_by=?, measured_at=?, correction_note=? WHERE id=?",
                (
                    str(wbgt),
                    str(adjustment),
                    measured_by,
                    measured_at,
                    note,
                    reading["id"],
                ),
            )
            return self.redirect(f"/heat/{reading['id']}")
        if form in ("withdraw", "restore"):
            if form == "withdraw" and reading["withdrawn"]:
                errors.append(f"Reading {reading['reading_id']} is already withdrawn.")
            if form == "restore" and not reading["withdrawn"]:
                errors.append(f"Reading {reading['reading_id']} is not withdrawn.")
            if form == "restore" and reading["withdrawn"] and not errors:
                # Restoring brings the reading back live at its
                # site, so the same site-life rule as recording
                # it applies: a reading measured after the site
                # closed (withdrawn before closure, so closure
                # was not blocked) stays withdrawn.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (reading["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, str(reading["measured_at"])[:10], "heat reading"
                )
                if problem:
                    errors.append(problem)
                if str(reading["measured_at"])[:10] > self.today_fn().isoformat():
                    errors.append(
                        f"measured_at {reading['measured_at']} is after "
                        f"today {self.today_fn().isoformat()}; a reading "
                        "is recorded after it is measured, so it stays "
                        "withdrawn — nothing was saved."
                    )
                # The identical reading may have been re-recorded
                # while this one was withdrawn; restoring would
                # count the same measurement twice.
                other = self._identical_standing_heat_reading(
                    conn,
                    int(reading["site_id"]),
                    str(reading["measured_at"]),
                    {
                        key: str(reading[key] or "")
                        for key in (
                            "area",
                            "unit",
                            "workload",
                            "measured_by",
                            "notes",
                        )
                    },
                    Decimal(str(reading["wbgt"])),
                    Decimal(str(reading["clothing_adjustment"])),
                    exclude_id=int(reading["id"]),
                )
                if other is not None:
                    errors.append(
                        f"Standing reading {other['reading_id']} already "
                        f"records this measurement; restoring "
                        f"{reading['reading_id']} would count it twice, "
                        "so it stays withdrawn. Nothing was saved."
                    )
            if errors:
                return self._heat_refusal(errors)
            reason = f.get("reason", "").strip()
            actor = f.get("actor", "").strip()
            verb = "withdrawn" if form == "withdraw" else "restored"
            entry = f"{verb}: {reason} ({actor}, {event_date})"
            note = (
                reading["correction_note"] + "; " + entry
                if reading["correction_note"]
                else entry
            )
            if form == "withdraw":
                conn.execute(
                    "UPDATE heat_readings SET withdrawn=1, "
                    "withdraw_reason=?, correction_note=? WHERE id=?",
                    (f"{reason} ({actor}, {event_date})", note, reading["id"]),
                )
            else:
                conn.execute(
                    "UPDATE heat_readings SET withdrawn=0, "
                    "withdraw_reason='', correction_note=? WHERE id=?",
                    (note, reading["id"]),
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
                "correction_note",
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
                    csv_cell(reading["correction_note"]),
                ]
            )
        return self.download("heat.csv", out.getvalue())
