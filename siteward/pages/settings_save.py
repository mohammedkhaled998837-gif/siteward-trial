"""General settings form save on the settings page."""

from datetime import date

from .. import forms as formlib
from .. import importing, store
from .common import Connection, Fields, PageMixin, Response
from .control_chars import control_char_error as _control_char


class SettingsSaveMixin(PageMixin):
    def _settings_save(self, conn: Connection, f: Fields) -> Response:
        current = store.current_manager(conn)
        current_since = store.get_setting(conn, "safety_manager_since")
        # Same stored spelling as the handover form: canonical
        # (NFC, invisible-format characters removed, single
        # spaces), so the first entry and a later handover
        # compare the same identity.
        manager = importing.canonical_id(f.get("safety_manager_name", current)).strip()
        since = f.get("safety_manager_since", current_since).strip()
        if bool(manager) != bool(since):
            return self.html(
                "Settings",
                self.errors_block(
                    [
                        (
                            "Safety manager name and effective-from date go "
                            "together; enter both or neither."
                        )
                    ]
                )
                + "<p><a href='/settings'>Settings</a></p>",
            )
        if since and not self.valid_date(since):
            return self.html(
                "Settings",
                self.errors_block(
                    [
                        (
                            f"Safety manager effective-from date '{since}' "
                            "is not a valid date."
                        )
                    ]
                )
                + "<p><a href='/settings'>Settings</a></p>",
            )
        horizon = store.future_horizon_days(conn)
        if (
            since
            and since != current_since
            and horizon is not None
            and (date.fromisoformat(since) - self.today_fn()).days > horizon
        ):
            # Recording the first manager (or correcting the
            # first entry) makes that person current at once,
            # so the future-date horizon the user chose in
            # Settings applies, as on the handover form. With
            # no horizon chosen there is no limit. An unchanged
            # legacy date is left alone so other settings stay
            # saveable.
            return self.html(
                "Settings",
                self.errors_block(
                    [
                        (
                            f"Safety manager effective-from date "
                            f"{since} is more than {horizon} days "
                            "ahead, the future-date horizon you "
                            "chose in Settings; recording the "
                            "manager makes them current. Nothing "
                            "was saved."
                        )
                    ]
                )
                + "<p><a href='/settings'>Settings</a></p>",
            )
        manager_changed = (manager, since) != (current, current_since)
        same_person = (
            bool(manager)
            and bool(current)
            and (importing.identity_key(manager) == importing.identity_key(current))
        )
        tenure_rows = conn.execute(
            "SELECT * FROM manager_tenure ORDER BY id"
        ).fetchall()
        issued = conn.execute("SELECT COUNT(*) FROM issued_reports").fetchone()[0]
        first_entry_correction = (
            current
            and len(tenure_rows) == 1
            and not issued
            and not tenure_rows[0]["effective_to"]
            and not tenure_rows[0]["reason"]
        )
        if (
            current
            and manager_changed
            and not first_entry_correction
            and not (same_person and since == current_since)
        ):
            return self.html(
                "Settings",
                self.errors_block(
                    [
                        (
                            f"The safety manager changes only through the "
                            f"handover form below, with a reason and an "
                            f"open-action choice — renaming {current} to "
                            f"{manager or '(blank)'} here would falsify the "
                            "tenure history."
                        )
                    ]
                )
                + "<p><a href='/settings'>Settings</a></p>",
            )
        changes = []
        values = {}
        for key in (
            "rule_set",
            "company_name",
            "import_date_format",
            "hours_grain",
            "hours_allocation",
            "trir_numerator",
            "training_alert_horizon_days",
            "future_date_horizon_days",
            "hot_work_fire_watch_minutes",
        ):
            values[key] = f.get(key, store.get_setting(conn, key)).strip()
        errors = []
        choices = {
            "rule_set": ("Country / recordkeeping regime", ("US-OSHA-1904",), True),
            "import_date_format": ("Import date format", ("DMY", "MDY"), True),
            "hours_grain": ("How hours are supplied", ("worker", "site"), True),
            "hours_allocation": (
                "Cross-month hours allocation",
                ("by_day", "period_start", "month_end"),
                False,
            ),
            "trir_numerator": ("TRIR numerator", ("HIJ", "GHIJ"), False),
        }
        for key, (label, allowed, required) in choices.items():
            if key not in f:
                continue
            value = values[key]
            if not value and required:
                errors.append(
                    f"{label} is required — choose one of {', '.join(allowed)}."
                )
            elif value and value not in allowed:
                errors.append(f"{label} '{value}' is not one of {', '.join(allowed)}.")
        if len(values["company_name"]) > 300:
            errors.append(
                f"Company legal name is too long — "
                f"{len(values['company_name'])} characters; "
                "the limit is 300."
            )
        if len(manager) > 300:
            errors.append(
                f"Safety manager name is too long — {len(manager)} "
                "characters; the limit is 300."
            )
        for label, value in (
            # As typed: values is stripped, and strip removes
            # VT/FF/NEL before the guard could name them.
            (
                "Company legal name",
                f.get("company_name", store.get_setting(conn, "company_name")),
            ),
            # As typed, not canonicalised, for the same reason
            # as the handover name above.
            ("Safety manager name", f.get("safety_manager_name", current)),
        ):
            if control := _control_char(label, value):
                errors.append(control)
        numeric: dict[str, tuple[str, int | None]] = {
            "future_date_horizon_days": ("Future-date horizon (days)", None),
            "training_alert_horizon_days": ("Training alert horizon (days)", 3650),
            "hot_work_fire_watch_minutes": ("Hot-work fire watch (minutes)", 1440),
        }
        clear_labels = {
            "future_date_horizon_days": "Clear the future-date horizon",
            "training_alert_horizon_days": "Clear the horizon",
            "hot_work_fire_watch_minutes": "Clear the fire watch",
        }
        for key, (label, maximum) in numeric.items():
            # The clear box sends 1 ticked, absent unticked; any
            # other typed value is refused by name, never read
            # silently as not-clear while the rest saves.
            typed_clear = f.get(f"clear_{key}", "")
            if typed_clear not in ("", "1"):
                errors.append(
                    f"{clear_labels[key]} '{typed_clear}' is not the "
                    "ticked value 1; tick the box to clear, or "
                    "leave it unticked."
                )
            if key not in f:
                continue
            value = values[key]
            old = store.get_setting(conn, key)
            if not value:
                if old and f.get(f"clear_{key}") != "1":
                    errors.append(
                        f"{label} is currently {old}; blanking it "
                        "needs the explicit clear box ticked, so "
                        "a set value is never lost by accident."
                    )
                continue
            # One whole-number guard: a superscript digit
            # passes isdigit() but int() raises on it, and
            # Arabic-Indic digits are stored canonically,
            # never verbatim.
            canonical = formlib.canonical_whole_number(value)
            digits = (canonical or "").lstrip("0") or "0"
            if canonical is None or (
                maximum is not None
                and (len(digits) > len(str(maximum)) or int(digits) > maximum)
            ):
                if maximum is None:
                    errors.append(
                        f"{label} '{value}' must be a whole number of days, 0 or more."
                    )
                else:
                    errors.append(
                        f"{label} '{value}' must be a whole number from 0 to {maximum}."
                    )
            else:
                values[key] = canonical
        for key, label in (
            *((k, v[0]) for k, v in choices.items()),
            *((k, v[0]) for k, v in numeric.items()),
        ):
            # As typed: values is stripped, and strip removes
            # VT/FF/NEL at either end before validation could
            # name them, so a poisoned choice or number would
            # save as the clean value in silence.
            if key in f and (control := _control_char(label, f[key])):
                errors.append(control)
        if errors:
            return self.html(
                "Settings",
                self.errors_block([*errors, "Nothing was saved."])
                + "<p><a href='/settings'>Settings</a></p>",
            )
        values["safety_manager_name"] = manager
        values["safety_manager_since"] = since
        for key, new in values.items():
            old = store.get_setting(conn, key)
            if old != new:
                changes.append(f"{key} {old or '(not set)'} -> {new or '(not set)'}")
            store.set_setting(conn, key, new)
        if manager and not tenure_rows:
            conn.execute(
                "INSERT INTO manager_tenure(name,effective_from) VALUES(?,?)",
                (manager, since),
            )
        elif manager_changed and first_entry_correction:
            conn.execute(
                "UPDATE manager_tenure SET name=?, effective_from=? WHERE id=?",
                (manager, since, tenure_rows[0]["id"]),
            )
        elif (
            manager
            and len(tenure_rows) == 1
            and not issued
            and not tenure_rows[0]["name"]
            and not tenure_rows[0]["effective_from"]
            and not tenure_rows[0]["effective_to"]
            and not tenure_rows[0]["reason"]
        ):
            # The sole tenure row is the cleared first entry
            # (both fields blanked as a correction). Recording
            # the next manager fills that row; without this the
            # new current manager never enters the history and
            # the blank row stays "current" forever.
            conn.execute(
                "UPDATE manager_tenure SET name=?, effective_from=? WHERE id=?",
                (manager, since, tenure_rows[0]["id"]),
            )
        if changes:
            store.audit(
                conn, "settings", "", "edited", "; ".join(changes), on=self.today_fn()
            )
        return self.redirect("/settings?saved=1")
