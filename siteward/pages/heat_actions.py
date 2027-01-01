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

from decimal import Decimal
from typing import cast

from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Response,
    Row,
    duplicate_id_error,
    moment,
)
from .heat_reading_actions import HeatReadingActionsMixin
from .heat_reading_actions import heat_band_for as heat_band_for
from .heat_reading_actions import heat_effective as heat_effective
from .heat_reading_actions import heat_status as heat_status
from .heat_reading_actions import parse_heat_minutes as parse_heat_minutes
from .heat_reading_actions import parse_heat_number as parse_heat_number


class HeatActionsMixin(HeatReadingActionsMixin):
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
    def _identical_standing_heat_reading(
        conn: Connection,
        site_id: int,
        measured_at: str,
        text: dict[str, str],
        wbgt: Decimal,
        adjustment: Decimal,
        exclude_id: int | None = None,
        skip_reading_id: str = "",
    ) -> Row | None:
        """The standing reading this one repeats, if any.

        Same site and moment, and area, unit, workload,
        measured_by and notes by identity (respelling counts as
        the same), with equal WBGT and clothing adjustment. A
        withdrawn reading never blocks.
        """
        for other in conn.execute(
            "SELECT * FROM heat_readings WHERE site_id=? "
            "AND measured_at=? AND withdrawn=0 ORDER BY id",
            (site_id, measured_at),
        ):
            if exclude_id is not None and int(other["id"]) == exclude_id:
                continue
            if (
                skip_reading_id
                and str(other["reading_id"]).lower() == skip_reading_id.lower()
            ):
                continue
            if (
                all(
                    identity_key(str(other[key])) == identity_key(text[key])
                    for key in ("area", "unit", "workload", "measured_by", "notes")
                )
                and Decimal(str(other["wbgt"])) == wbgt
                and Decimal(str(other["clothing_adjustment"])) == adjustment
            ):
                return cast(Row, other)
        return None

    @staticmethod
    def _heat_unit_error(unit: str) -> str:
        if unit in ("C", "F"):
            return ""
        return (
            f"unit '{unit}' is not C or F; enter the unit the "
            "meter and the schedule use."
        )

    @staticmethod
    def _heat_band_rest_error(
        live: list[Row], band_id: str, threshold: Decimal, rest: int, unit: str
    ) -> str | None:
        # Rest breaks lengthen as heat stress rises, so a live
        # band's rest minutes must not fall as its WBGT threshold
        # rises: a row typed from the wrong line of the site heat
        # plan (or with work and rest swapped) would otherwise
        # show the crew less rest at the higher temperature.
        # Equal rest at a higher threshold stands.
        for row in sorted(live, key=lambda r: Decimal(str(r["wbgt_at_least"]))):
            other_threshold = Decimal(str(row["wbgt_at_least"]))
            other_rest = int(row["rest_minutes"])
            if (other_threshold < threshold and other_rest > rest) or (
                other_threshold > threshold and other_rest < rest
            ):
                if other_threshold < threshold:
                    low_id, low_at, low_rest = (
                        row["band_id"],
                        other_threshold,
                        other_rest,
                    )
                    high_id, high_at, high_rest = band_id, threshold, rest
                else:
                    low_id, low_at, low_rest = band_id, threshold, rest
                    high_id, high_at, high_rest = (
                        row["band_id"],
                        other_threshold,
                        other_rest,
                    )
                return (
                    f"Band {high_id} at WBGT {unit} {high_at} or above "
                    f"gives {high_rest} rest minutes, less than band "
                    f"{low_id} at WBGT {unit} {low_at} or above with "
                    f"{low_rest} rest minutes; rest must not fall as "
                    "WBGT rises, so check the work and rest minutes "
                    "against the site heat plan — nothing was saved."
                )
        return None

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
        duplicate = duplicate_id_error(
            conn, "heat_bands", "band_id", values["band_id"], "Band ID", "band"
        )
        if duplicate:
            errors.append(duplicate)
        if threshold is not None and not site_error and not unit_error:
            live = conn.execute(
                "SELECT band_id, wbgt_at_least, rest_minutes FROM heat_bands "
                "WHERE site_id=? AND unit=? AND withdrawn=0",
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
            if rest is not None:
                rest_error = self._heat_band_rest_error(
                    live, values["band_id"], threshold, rest, values["unit"]
                )
                if rest_error:
                    errors.append(rest_error)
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
        elif not site_error and values["measured_at"]:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (int(values["site_id"]),)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["measured_at"][:10], "heat reading"
            )
            if problem:
                errors.append(problem)
        if self._heat_moment_ok(values["measured_at"]) and (
            values["measured_at"][:10] > self.today_fn().isoformat()
        ):
            # A reading records a measurement already taken: dated
            # after today (one day late is the usual typo) it would
            # count in a band and set today's work/rest schedule
            # from a measurement nobody has taken yet.
            errors.append(
                f"measured_at {values['measured_at']} is after today "
                f"{self.today_fn().isoformat()}; a reading is recorded "
                "after it is measured — nothing was saved."
            )
        duplicate = duplicate_id_error(
            conn,
            "heat_readings",
            "reading_id",
            values["reading_id"],
            "Reading ID",
            "reading",
        )
        if duplicate:
            errors.append(duplicate)
        if (
            not site_error
            and self._heat_moment_ok(values["measured_at"])
            and wbgt is not None
            and adjustment is not None
        ):
            # The identical live reading resubmitted under a new id
            # is the same measurement entered twice: it would
            # double the readings and in-a-band counts. A withdrawn
            # reading does not block re-recording.
            other = self._identical_standing_heat_reading(
                conn,
                int(values["site_id"]),
                values["measured_at"],
                values,
                wbgt,
                adjustment,
                skip_reading_id=values["reading_id"],
            )
            if other is not None:
                errors.append(
                    f"This reading is already recorded as "
                    f"{other['reading_id']} with the same site, area, "
                    f"moment, WBGT and clothing adjustment; the same "
                    f"measurement is never recorded twice. "
                    f"Nothing was saved."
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
        # The shared strict moment: YYYY-MM-DD HH:MM with its
        # zeros, so the stored text orders and compares as the
        # moment it names on every board that reads it.
        return moment(value) is not None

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
        future = self.future_event_date_error(event_date)
        if future:
            errors.append(future)
        if form == "band_withdraw" and band["withdrawn"]:
            errors.append(f"Band {band['band_id']} is already withdrawn.")
        if form == "band_restore" and not band["withdrawn"]:
            errors.append(f"Band {band['band_id']} is not withdrawn.")
        if form == "band_restore" and band["withdrawn"]:
            live = conn.execute(
                "SELECT band_id, wbgt_at_least, rest_minutes FROM heat_bands "
                "WHERE site_id=? AND unit=? AND withdrawn=0 AND id<>?",
                (band["site_id"], band["unit"], band["id"]),
            ).fetchall()
            for row in live:
                if Decimal(row["wbgt_at_least"]) == Decimal(band["wbgt_at_least"]):
                    errors.append(
                        f"Band {row['band_id']} already stands at this "
                        "threshold; restoring would count a reading "
                        "under two bands."
                    )
            rest_error = self._heat_band_rest_error(
                live,
                str(band["band_id"]),
                Decimal(str(band["wbgt_at_least"])),
                int(band["rest_minutes"]),
                str(band["unit"]),
            )
            if rest_error:
                errors.append(rest_error)
        if errors:
            return self._heat_refusal(errors)
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        # Withdraw/restore events accumulate in withdraw_reason so
        # a restored band still names why it was withdrawn, by
        # whom and when; the withdrawn flag alone says the state.
        event = (
            f"{'withdrawn' if form == 'band_withdraw' else 'restored'}: "
            f"{reason} ({actor}, {event_date})"
        )
        history = band["withdraw_reason"] or ""
        if history and ": " not in history:
            # Row withdrawn before history was kept: name it first.
            history = f"withdrawn: {history}"
        history = f"{history}; {event}" if history else event
        conn.execute(
            "UPDATE heat_bands SET withdrawn=?, withdraw_reason=? WHERE id=?",
            (1 if form == "band_withdraw" else 0, history, band["id"]),
        )
        return self.redirect("/heat")
