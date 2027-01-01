"""Exposure sample detail page and its actions.

One sample in full: convert an exceedance into exactly one
corrective action, correct the recorded values, or withdraw the
sample with a reason — each step kept in the sample history.
"""

from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, cast

from .. import store
from .common import Connection, Fields, PageMixin, Response, Row
from .exposure_io import _percent, _status


def _number(text: str) -> Decimal | None:
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= 0 or value.adjusted() > 12:
        return None
    return value


class ExposureDetailActionsMixin(PageMixin):
    if TYPE_CHECKING:

        def _row(self, conn: Connection, pk: str) -> Row | None: ...

        def _exposure_refusal(self, row: Row, errors: list[str]) -> Response: ...

        def _history(
            self, conn: Connection, row: Row, event: str, detail: str, when: str
        ) -> None: ...

        def _event_fields(self, f: Fields) -> tuple[str, str, str, list[str]]: ...

        def _identical_standing_sample(
            self,
            conn: Connection,
            row: Row,
            sampled_by: str,
            measured: Decimal,
            limit: Decimal,
            sampled_date: str | None = None,
        ) -> Row | None: ...

    def _exposure_correct(self, conn: Connection, row: Row, f: Fields) -> Response:
        measured = f.get("measured_value", "").strip()
        limit = f.get("limit_value", "").strip()
        sampler = f.get("sampled_by", "").strip() or str(row["sampled_by"])
        sampled_date = (
            f.get("sampled_date", "").strip()
            if "sampled_date" in f
            else str(row["sampled_date"])
        )
        reason, actor, event_date, errors = self._event_fields(f)
        if "sampled_by" in f and not f.get("sampled_by", "").strip():
            errors.append("sampled_by is empty; enter it.")
        if "sampled_date" in f:
            # Same guards as recording the sample: a mistyped date
            # is corrected on its screen, never into the future or
            # outside the site's life.
            if not sampled_date:
                errors.append("sampled_date is empty; enter it.")
            elif not self.valid_date(sampled_date):
                errors.append(
                    f"sampled_date '{sampled_date}' is not a valid YYYY-MM-DD date."
                )
            elif sampled_date > self.today_fn().isoformat():
                errors.append(
                    f"sampled_date {sampled_date} is after today "
                    f"{self.today_fn().isoformat()}; a sample is recorded "
                    "after it is taken, so enter the date it was sampled. "
                    "Nothing was saved."
                )
            else:
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (row["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(site, sampled_date, "sample")
                if problem:
                    errors.append(problem)
                elif (
                    row["action_id"]
                    and row["action_due_date"]
                    and sampled_date > str(row["action_due_date"])
                ):
                    errors.append(
                        f"Sample {row['sample_id']} is converted to action "
                        f"#{row['action_id']} '{row['action_title']}' due "
                        f"{row['action_due_date']}; correcting sampled_date "
                        f"to {sampled_date} would leave that action due "
                        "before the sample that found the exceedance. "
                        "Nothing was saved."
                    )
        for key, value in (
            ("measured_value", measured),
            ("limit_value", limit),
        ):
            if not value:
                errors.append(f"{key} is empty; enter it.")
            elif _number(value) is None:
                errors.append(f"{key} '{value}' is not a positive number.")
        if (
            not errors
            and sampler == str(row["sampled_by"])
            and sampled_date == str(row["sampled_date"])
            and _number(measured) == _number(str(row["measured_value"]))
            and _number(limit) == _number(str(row["limit_value"]))
        ):
            errors.append(
                f"Sample {row['sample_id']} already stands with these "
                "values; nothing was changed."
            )
        corrected_measured = _number(measured)
        corrected_limit = _number(limit)
        if (
            not errors
            and row["action_id"]
            and row["action_status"] == "open"
            and _status(row) == "over limit"
            and corrected_measured is not None
            and corrected_limit is not None
            and corrected_measured <= corrected_limit
        ):
            # The open action was raised for this exceedance and
            # its description freezes the over-limit figures:
            # correcting the sample to not over underneath it
            # would leave the crew chasing an exceedance that, as
            # corrected, never happened, with nobody told. Same
            # linked-work rule as withdrawing a converted sample:
            # deal with the action on its own screen first.
            errors.append(
                f"Sample {row['sample_id']} is converted to open "
                f"action #{row['action_id']} "
                f"'{row['action_title']}'; correcting it to "
                f"measured {measured} {row['unit']} against "
                f"entered limit {limit} {row['unit']} would make "
                "it not over its limit while that action still "
                "stands open for the exceedance. Close or withdraw "
                "that action on its screen first, so the sample "
                "and the work stay linked. Nothing was saved."
            )
        if (
            not errors
            and corrected_measured is not None
            and corrected_limit is not None
        ):
            # A correction must not turn this sample into a second
            # copy of a standing one: recording and restoring refuse
            # the identical measurement twice, and correcting into
            # it would double the live and over-limit counts the
            # same way.
            other = self._identical_standing_sample(
                conn,
                row,
                sampler,
                corrected_measured,
                corrected_limit,
                sampled_date,
            )
            if other is not None:
                errors.append(
                    f"Correcting {row['sample_id']} would make it "
                    f"identical to standing sample {other['sample_id']} "
                    "(same site, agent, date, sampler, measured value "
                    "and limit); the same measurement is never "
                    f"recorded twice, so {row['sample_id']} stands as "
                    "recorded. Nothing was saved."
                )
        if errors:
            return self._exposure_refusal(row, errors)
        conn.execute(
            "UPDATE exposure_samples SET sampled_date=?, sampled_by=?, "
            "measured_value=?, limit_value=? WHERE id=?",
            (sampled_date, sampler, measured, limit, row["id"]),
        )
        if row["action_id"] and (
            measured != str(row["measured_value"]) or limit != str(row["limit_value"])
        ):
            # Conversion copied the measured and limit figures
            # into the action description the owner is chased
            # with; carry a correction of either into that copy,
            # or the crew works to superseded numbers. A
            # description deliberately rewritten since conversion
            # no longer stands as the exact copy and is untouched.
            old_copy = (
                f"Exposure exceedance {row['sample_id']}: "
                f"{row['agent']} measured {row['measured_value']} "
                f"{row['unit']} against entered limit "
                f"{row['limit_value']} {row['unit']} "
                f"({_percent(row)}% of limit; {row['limit_basis']})."
            )
            corrected = cast(
                Row,
                {"measured_value": measured, "limit_value": limit},
            )
            new_copy = (
                f"Exposure exceedance {row['sample_id']}: "
                f"{row['agent']} measured {measured} "
                f"{row['unit']} against entered limit "
                f"{limit} {row['unit']} "
                f"({_percent(corrected)}% of limit; "
                f"{row['limit_basis']})."
            )
            carried = conn.execute(
                "UPDATE actions SET description=? WHERE id=? AND description=?",
                (new_copy, row["action_id"], old_copy),
            )
            if carried.rowcount:
                store.log_action(
                    conn,
                    int(row["action_id"]),
                    "description corrected",
                    f"Sample {row['sample_id']} corrected: "
                    f"{old_copy} -> {new_copy}; {reason}",
                    on=self.today_fn(),
                )
        self._history(
            conn,
            row,
            "corrected",
            f"Sampled date {row['sampled_date']} -> {sampled_date}. "
            f"Sampled by {row['sampled_by']} -> {sampler}. "
            f"Measured {row['measured_value']} -> {measured} {row['unit']}, "
            f"limit {row['limit_value']} -> {limit} {row['unit']}: "
            f"{reason} ({actor})",
            event_date,
        )
        return self.redirect(f"/exposure/{row['id']}")

    def _exposure_withdraw(
        self, conn: Connection, row: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._event_fields(f)
        if form == "withdraw" and row["withdrawn"]:
            errors.append(f"Sample {row['sample_id']} is already withdrawn.")
        if form == "withdraw" and row["action_id"]:
            # Same rule as a converted hazard report: the sample
            # and the work it raised stay linked, so the live
            # action is dealt with on its own screen first.
            errors.append(
                f"Sample {row['sample_id']} is converted to action "
                f"#{row['action_id']}; withdraw that action on its "
                "screen instead, so the sample and the work stay "
                "linked. Nothing was saved."
            )
        if form == "restore" and not row["withdrawn"]:
            errors.append(f"Sample {row['sample_id']} is not withdrawn.")
        if form == "restore" and row["withdrawn"]:
            # Restoring brings the sample back live at its site, so
            # the same site-life rule as recording it applies: a
            # sample dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (row["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(row["sampled_date"]), "sample")
            if problem:
                errors.append(problem)
            # The identical sample may have been re-recorded while
            # this one was withdrawn (a withdrawn sample does not
            # block re-recording); restoring beside that standing
            # copy would count one measurement twice, the same
            # identity comparison the recording door refuses.
            other = self._identical_standing_sample(
                conn,
                row,
                str(row["sampled_by"]),
                Decimal(str(row["measured_value"])),
                Decimal(str(row["limit_value"])),
            )
            if other is not None:
                errors.append(
                    f"This sample is already recorded as "
                    f"{other['sample_id']} with the same site, agent, "
                    f"date, measured value and limit; restoring "
                    f"{row['sample_id']} beside it would count the "
                    f"same measurement twice, so nothing was saved. "
                    f"Withdraw {other['sample_id']} first if this "
                    f"record is the right one."
                )
        if errors:
            return self._exposure_refusal(row, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE exposure_samples SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", row["id"]),
            )
        else:
            conn.execute(
                "UPDATE exposure_samples SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (row["id"],),
            )
        self._history(conn, row, form, f"{reason} ({actor})", event_date)
        return self.redirect(f"/exposure/{row['id']}")
