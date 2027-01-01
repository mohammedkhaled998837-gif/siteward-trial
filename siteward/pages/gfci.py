"""GFCI / assured grounding test log.

29 CFR 1926.404(b)(1)(i) gives the employer a choice:
GFCIs as in (b)(1)(ii) — approved GFCIs for personnel
protection on 120-volt, single-phase, 15- and 20-ampere
receptacle outlets not part of the permanent wiring and
in use by employees — or an assured equipment grounding
conductor program as in (b)(1)(iii): written program at
the jobsite (A), designated competent persons (B),
visual inspection before each day's use (C), continuity
and correct-attachment tests (D), those tests before
first use, before return to service after repairs,
before use after a suspected-damage incident, and at
intervals not exceeding 3 months (6 months fixed and
not exposed to damage) (E), no use of equipment that
has not met the paragraph (F), tests recorded (G)
(https://www.ecfr.gov/current/title-29/section-1926.404).

Each item is recorded under the route the manager
declares, with the test interval in months the manager
enters; nothing is preselected. An assured-grounding
interval longer than the (E)(4) cap is flagged. For
GFCI items the paragraph sets no test interval, so the
entered interval is the site program's own. A fail
names the defect and the item is do-not-use until a
later pass of the same kind. Next due is the earliest
due date over the kinds the declared route requires,
each from its latest standing test of that kind (or
the in-service date) plus the entered months.
"""

from typing import cast

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    site_id_error,
    written_whole_value,
)
from .gfci_actions import cap_flag, item_flags
from .gfci_detail import KIND_LABELS, GfciDetailMixin


class GfciMixin(GfciDetailMixin):
    def _gfci_item(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT g.*, s.name AS site_name FROM gfci_items g "
                "JOIN sites s ON s.id=g.site_id WHERE g.id=?",
                (pk,),
            ).fetchone(),
        )

    def _gfci_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT g.*, s.name AS site_name FROM gfci_items g "
                "JOIN sites s ON s.id=g.site_id "
                "ORDER BY g.in_service_date, g.id"
            ).fetchall(),
        )

    def _tests_by_item(self, conn: Connection) -> dict[int, list[Row]]:
        grouped: dict[int, list[Row]] = {}
        for row in conn.execute("SELECT * FROM gfci_tests ORDER BY tested_date, id"):
            grouped.setdefault(int(row["item_pk"]), []).append(cast(Row, row))
        return grouped

    @staticmethod
    def _interval_months_errors(value: str) -> list[str]:
        # Decimal digits in any script count, leading zeros are
        # padding not size, and zero in any script is below 1;
        # superscripts are digits but not decimal.
        if not value.isdecimal() or not 1 <= written_whole_value(value) <= 999:
            return [
                (
                    f"test_interval_months '{value}' is not a whole "
                    "number of months of at least 1; enter the "
                    "interval your program uses — none is preselected."
                )
            ]
        return []

    @staticmethod
    def _gfci_status(flags: dict[str, object]) -> str:
        if not flags["live"]:
            return "withdrawn"
        if flags["do_not_use"]:
            return "do not use"
        if flags["never"]:
            return "never tested"
        return "live"

    # -- list + create --------------------------------------------------
    def gfci(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._gfci_create(conn, f)
        today = self.today_fn().isoformat()
        rows = self._gfci_rows(conn)
        tests = self._tests_by_item(conn)
        flagged = [
            (item, item_flags(item, tests.get(int(item["id"]), []), today))
            for item in rows
        ]
        live = [(i, fl) for i, fl in flagged if fl["live"]]
        overdue = [(i, fl) for i, fl in live if fl["overdue_days"]]
        do_not_use = [(i, fl) for i, fl in live if fl["do_not_use"]]
        never = [(i, fl) for i, fl in live if fl["never"]]

        def named(items: list[tuple[Row, dict[str, object]]], extra: str) -> str:
            out = ""
            for item, flags in items:
                last = cast(Row | None, flags["last"])
                detail = extra.format(
                    due=flags["due"],
                    days=flags["overdue_days"],
                    defect=esc(last["defect"]) if last is not None else "",
                )
                out += (
                    f"<li><a href='/gfci/{item['id']}'>"
                    f"{esc(item['item_id'])}</a> {esc(item['description'])} "
                    f"at {esc(item['location'])} "
                    f"({esc(item['site_name'])}), competent person "
                    f"{esc(item['competent_person'])} — {detail}</li>"
                )
            return out

        rows_html = ""
        for item, flags in flagged:
            status = self._gfci_status(flags)
            flag = ""
            if flags["overdue_days"]:
                flag = (
                    f" <b class='overdue'>overdue by {flags['overdue_days']} days</b>"
                )
            elif flags["live"] and flags["due"] == today:
                flag = " <b>due today</b>"
            cap = cap_flag(item)
            cap_html = f" <b class='overdue'>{esc(cap)}</b>" if cap else ""
            last = cast(Row | None, flags["last"])
            last_text = (
                f"{esc(last['tested_date'])} {esc(last['test_kind'])} "
                f"{esc(last['result'])}"
                if last is not None
                else "never tested"
            )
            rows_html += (
                f"<tr><td><a href='/gfci/{item['id']}'>"
                f"{esc(item['item_id'])}</a></td>"
                f"<td>{esc(item['site_name'])}</td>"
                f"<td>{esc(item['location'])}</td>"
                f"<td>{esc(item['description'])}</td>"
                "<td>"
                + esc(KIND_LABELS.get(item["protection_kind"], item["protection_kind"]))
                + "</td>"
                f"<td>{esc(item['competent_person'])}</td>"
                f"<td>{last_text}</td><td>{status}</td>"
                f"<td>{flags['due']}{flag}{cap_html}</td></tr>"
            )
        body = (
            "<h1>GFCI / assured grounding tests</h1>"
            "<p>Each cord set, receptacle or cord-and-plug item "
            "under the protection route you declare, with the "
            "test interval in months you enter; nothing is "
            "preselected. 29 CFR 1926.404(b)(1)(i) allows either "
            "GFCIs under (b)(1)(ii) or an assured equipment "
            "grounding conductor program under (b)(1)(iii); "
            "assured-grounding tests are due at intervals not "
            "exceeding 3 months — 6 months for cord sets and "
            "receptacles fixed and not exposed to damage "
            "((b)(1)(iii)(E)(4)) — and tests are recorded "
            "((b)(1)(iii)(G)). An entered interval longer than "
            "that cap is flagged.</p>"
            f"<div class='card'>Live items: {len(live)} · "
            f"overdue tests: {len(overdue)} · "
            f"do not use: {len(do_not_use)} · "
            f"never tested: {len(never)} (as of {today})</div>"
            + (
                "<h2>Overdue tests</h2><ul>"
                + named(
                    overdue,
                    "next test due {due}, "
                    "<b class='overdue'>overdue by {days} days</b>",
                )
                + "</ul>"
                if overdue
                else ""
            )
            + (
                "<h2>Do not use</h2><ul>"
                + named(do_not_use, "failed test, defect: {defect}")
                + "</ul>"
                if do_not_use
                else ""
            )
            + (
                "<h2>Never tested</h2><ul>"
                + named(never, "next test due {due} from in-service date")
                + "</ul>"
                if never
                else ""
            )
            + "<p><a href='/gfci.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Register item</h2>"
            "<label>Item ID</label><input name='item_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Location</label><input name='location'>"
            "<label>Description</label><input name='description'>"
            "<label>Protection route</label>"
            "<select name='protection_kind'>"
            "<option value=''>— choose —</option>"
            "<option value='gfci'>GFCI — 1926.404(b)(1)(ii)</option>"
            "<option value='assured_grounding'>"
            "assured grounding program — 1926.404(b)(1)(iii)</option>"
            "</select>"
            "<label>Fixed and not exposed to damage?</label>"
            "<select name='fixed_not_exposed'>"
            "<option value=''>— choose —</option>"
            "<option value='yes'>yes, fixed and not exposed</option>"
            "<option value='no'>no</option>"
            "</select>"
            "<label>Competent person</label>"
            "<input name='competent_person'>"
            "<label>In-service date (YYYY-MM-DD)</label>"
            "<input name='in_service_date'>"
            "<label>Test interval in months — you enter it</label>"
            "<input name='test_interval_months'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Register item</button></form>"
            "<table><tr><th>Item</th><th>Site</th><th>Location</th>"
            "<th>Description</th><th>Protection</th>"
            "<th>Competent person</th><th>Last test</th>"
            "<th>Status</th><th>Next test due</th></tr>" + rows_html + "</table>"
        )
        return self.html("GFCI / assured grounding tests", body)

    def _gfci_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "item_id",
            "site_id",
            "location",
            "description",
            "protection_kind",
            "fixed_not_exposed",
            "competent_person",
            "in_service_date",
            "test_interval_months",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "item_id",
                "site_id",
                "location",
                "description",
                "protection_kind",
                "fixed_not_exposed",
                "competent_person",
                "in_service_date",
            )
            if not values[k]
        ]
        if values["protection_kind"] and values["protection_kind"] not in KIND_LABELS:
            errors.append(
                f"protection_kind '{values['protection_kind']}' is not "
                "a protection route; choose gfci or assured_grounding."
            )
        if values["fixed_not_exposed"] and values["fixed_not_exposed"] not in (
            "yes",
            "no",
        ):
            errors.append(
                f"fixed_not_exposed '{values['fixed_not_exposed']}' "
                "is not yes or no; declare whether the item is "
                "fixed and not exposed to damage."
            )
        if values["in_service_date"] and not self.valid_date(values["in_service_date"]):
            errors.append(
                f"in_service_date '{values['in_service_date']}' is "
                "not a valid YYYY-MM-DD date."
            )
        elif future := self.future_event_date_error(
            values["in_service_date"], "in_service_date"
        ):
            errors.append(future)
        errors += self._interval_months_errors(values["test_interval_months"])
        if values["site_id"]:
            site_error = site_id_error(conn, values["site_id"])
            if site_error:
                errors.append(site_error)
            elif values["site_id"].isdigit() and self.valid_date(
                values["in_service_date"]
            ):
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (int(values["site_id"]),)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, values["in_service_date"], "GFCI item"
                )
                if problem:
                    errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "gfci_items", "item_id", values["item_id"], "Item ID", "item"
        )
        if duplicate:
            errors.append(duplicate)
        if not errors:
            identical = self._gfci_duplicate_error(
                conn,
                site_id=int(values["site_id"]),
                location=values["location"],
                description=values["description"],
                protection_kind=values["protection_kind"],
                fixed_not_exposed=1 if values["fixed_not_exposed"] == "yes" else 0,
                competent_person=values["competent_person"],
                in_service_date=values["in_service_date"],
                interval_months=written_whole_value(values["test_interval_months"]),
                notes=values["notes"],
            )
            if identical:
                errors.append(identical)
        if errors:
            return self.html(
                "GFCI / assured grounding tests",
                self.errors_block(errors)
                + "<p><a href='/gfci'>GFCI / assured grounding tests</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO gfci_items(item_id, site_id, location, "
            "description, protection_kind, fixed_not_exposed, "
            "competent_person, in_service_date, "
            "test_interval_months, notes) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                values["item_id"],
                int(values["site_id"]),
                values["location"],
                values["description"],
                values["protection_kind"],
                1 if values["fixed_not_exposed"] == "yes" else 0,
                values["competent_person"],
                values["in_service_date"],
                written_whole_value(values["test_interval_months"]),
                values["notes"],
            ),
        )
        return self.redirect(f"/gfci/{cur.lastrowid}")
