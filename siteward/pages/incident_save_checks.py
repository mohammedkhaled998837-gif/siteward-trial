"""Incident time/choice checks, split from incident_save."""

from collections.abc import Callable

from .. import forms as formlib
from .. import rules
from .common import Fields
from .control_chars import first_control_char


class IncidentSaveChecksMixin:
    def _incident_times_choices(
        self,
        f: Fields,
        errors: list[str],
        pick: Callable[..., str],
        flags: dict[str, bool],
        restriction_days: int,
    ) -> tuple[dict[str, str], bool]:
        # One whole-number guard per part: a superscript digit
        # passes isdigit() but int() raises on it, and Arabic-Indic
        # digits are stored in the canonical HH:MM spelling, never
        # verbatim.
        times: dict[str, str] = {}
        for field, label in (
            ("incident_time", "Time of incident"),
            ("time_began_work", "Time work began"),
        ):
            raw = f.get(field, "").strip()
            times[field] = ""
            if not raw:
                continue
            parts = raw.split(":")
            canonical = [formlib.canonical_whole_number(part) for part in parts]
            ok = (
                len(parts) == 2
                and all(c is not None for c in canonical)
                and len(parts[1]) == 2
                and len((canonical[0] or "").lstrip("0") or "0") <= 2
                and 0 <= int(canonical[0] or "0") <= 23
                and 0 <= int(canonical[1] or "0") <= 59
            )
            if not ok:
                errors.append(
                    f"{label} '{raw}' is not a time of day "
                    "(HH:MM, 00:00-23:59); nothing was saved."
                )
            else:
                times[field] = (
                    f"{int(canonical[0] or '0'):02d}:{int(canonical[1] or '0'):02d}"
                )
        restricted = flags["restricted"] or restriction_days > 0
        # Closed choice lists, read as typed: a value the form
        # never offered (banana, EATING, a VT-padded eating) used
        # to be stored verbatim and ignored by the decision, so
        # the case froze a bogus choice with no effect; the
        # injury/illness type was refused without naming what was
        # typed. Empty is none (required for the type); anything
        # else not offered is refused by name.
        for field, label, offered in (
            ("case_type", "Injury/illness type", rules.CASE_TYPES),
            (
                "work_related_exception",
                "Work-related exception",
                rules.WORK_RELATED_EXCEPTIONS,
            ),
            (
                "special_criterion",
                "Special recording criterion",
                rules.SPECIAL_CRITERIA,
            ),
        ):
            typed = f.get(field, "")
            if field == "case_type" and not typed:
                errors.append("Choose a valid injury/illness type.")
            elif typed and typed not in offered:
                bad = first_control_char(typed)
                shown = f"U+{ord(bad):04X}" if bad else f"'{typed}'"
                tail = (
                    "choose from the list. Nothing was saved."
                    if field == "case_type"
                    else "choose from the list or leave it empty. Nothing was saved."
                )
                errors.append(
                    f"{label} {shown} is not one of the choices offered; {tail}"
                )
        # Sex is M, F, or blank if unknown (the ITA case-file
        # spec), as the worker screen and roster import already
        # refuse anything else by name. Read the picked value so
        # a typed letter and a roster-picked one alike are
        # refused here, instead of standing on the case and
        # being silently blanked in the ITA file.
        sex = pick("sex", "sex").upper()
        if sex not in ("", "M", "F"):
            errors.append(
                f"Sex '{sex}' must be M or F (or blank if unknown); nothing was saved."
            )
        return times, restricted
