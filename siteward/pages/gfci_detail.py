"""GFCI / assured grounding item detail page and its refusal page.

Split from gfci.py by job: the list and create pages stay there,
the detail page lives here. GfciMixin inherits this mixin, so the
real _gfci_refusal below overrides the stub in gfci_actions.py.
"""

from typing import TYPE_CHECKING

from .common import Connection, Fields, Files, Response, Row, esc
from .gfci_actions import GfciActionsMixin, cap_flag, item_flags, last_test

KIND_LABELS = {
    "gfci": "GFCI (1926.404(b)(1)(ii))",
    "assured_grounding": "assured grounding (1926.404(b)(1)(iii))",
}


class GfciDetailMixin(GfciActionsMixin):
    if TYPE_CHECKING:
        # Provided by GfciMixin, which inherits this mixin.
        def _gfci_item(self, conn: Connection, pk: str) -> Row | None: ...

        def _tests_by_item(self, conn: Connection) -> dict[int, list[Row]]: ...

        @staticmethod
        def _gfci_status(flags: dict[str, object]) -> str: ...

    # -- detail + actions -----------------------------------------------
    def gfci_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        item = self._gfci_item(conn, pk)
        if item is None:
            return self.html("GFCI item", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._gfci_action(conn, item, f)
        today = self.today_fn().isoformat()
        tests = self._tests_by_item(conn).get(int(item["id"]), [])
        flags = item_flags(item, tests, today)
        status = self._gfci_status(flags)
        flag = ""
        if flags["overdue_days"]:
            flag = f" <b class='overdue'>overdue by {flags['overdue_days']} days</b>"
        cap = cap_flag(item)
        cap_html = f"<br><b class='overdue'>{esc(cap)}</b>" if cap else ""
        last = last_test(tests)
        body = (
            f"<h1>{esc(item['item_id'])} — GFCI / assured grounding</h1>"
            f"<p>Site: {esc(item['site_name'])} · "
            f"location: {esc(item['location'])}<br>"
            f"Description: {esc(item['description'])}<br>"
            f"Protection: "
            f"{esc(KIND_LABELS.get(item['protection_kind'], item['protection_kind']))}"
            f" · fixed and not exposed to damage: "
            f"{'yes' if item['fixed_not_exposed'] else 'no'}<br>"
            f"Competent person: {esc(item['competent_person'])}<br>"
            f"In service: {esc(item['in_service_date'])} · test every "
            f"{item['test_interval_months']} months as entered · "
            f"next test due {flags['due']}{flag}{cap_html}<br>"
            f"Status: <b>{status}</b>"
            + (f" ({esc(item['withdraw_reason'])})" if status == "withdrawn" else "")
            + (
                f" — defect: {esc(last['defect'])}"
                if status == "do not use" and last is not None
                else ""
            )
            + "</p>"
            f"<p>{esc(item['notes'])}</p>"
            + (
                f"<p>{esc(item['correction_note'])}</p>"
                if item["correction_note"]
                else ""
            )
            + "<p><a href='/gfci'>All GFCI / assured grounding items</a></p>"
            "<h2>Tests</h2><ul>"
        )
        for test in tests:
            state = "withdrawn" if test["withdrawn"] else "standing"
            body += (
                f"<li>{esc(test['tested_date'])} by "
                f"{esc(test['tested_by'])} — {esc(test['test_kind'])} "
                f"({esc(test['trigger'])}) {esc(test['result'])}"
                + (f" (defect: {esc(test['defect'])})" if test["defect"] else "")
                + f" [{state}]"
                + (
                    f" {esc(test['withdraw_reason'])}"
                    if test["withdraw_reason"]
                    else ""
                )
                + "</li>"
            )
        body += "</ul>"
        if not item["withdrawn"]:
            body += (
                "<form method='post' class='card'><h2>Record test</h2>"
                "<input type='hidden' name='form' value='test'>"
                "<label>Tested date (YYYY-MM-DD)</label>"
                "<input name='tested_date'>"
                "<label>Tested by</label><input name='tested_by'>"
                "<label>Test kind</label><select name='test_kind'>"
                "<option value=''>— choose —</option>"
                "<option value='gfci_trip'>GFCI trip test</option>"
                "<option value='continuity'>"
                "grounding conductor continuity — (b)(1)(iii)(D)(1)</option>"
                "<option value='correct_attachment'>"
                "correct attachment — (b)(1)(iii)(D)(2)</option>"
                "</select>"
                "<label>Trigger</label><select name='trigger'>"
                "<option value=''>— choose —</option>"
                "<option value='first_use'>before first use — (E)(1)</option>"
                "<option value='after_repair'>"
                "before return to service after repair — (E)(2)</option>"
                "<option value='after_incident'>"
                "after suspected-damage incident — (E)(3)</option>"
                "<option value='periodic'>periodic interval — (E)(4)</option>"
                "</select>"
                "<label>Result</label><select name='result'>"
                "<option value=''>— choose —</option>"
                "<option value='pass'>pass</option>"
                "<option value='fail'>fail</option>"
                "</select>"
                "<label>Defect (name it on a fail)</label>"
                "<input name='defect'>"
                "<label>Notes</label><input name='notes'>"
                "<button>Record test</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct item</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Location</label>"
                f"<input name='location' value='{esc(item['location'])}'>"
                "<label>Description</label>"
                f"<input name='description' value='{esc(item['description'])}'>"
                "<label>Test interval in months</label>"
                "<input name='test_interval_months' "
                f"value='{item['test_interval_months']}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'>"
                "<h2>Withdraw item</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Withdraw</button></form>"
            )
        else:
            body += (
                "<form method='post' class='card'><h2>Restore item</h2>"
                "<input type='hidden' name='form' value='restore'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Restore</button></form>"
            )
        for test in tests:
            form = "restore_test" if test["withdrawn"] else "withdraw_test"
            label = "Restore" if test["withdrawn"] else "Withdraw"
            body += (
                "<form method='post' class='card'>"
                f"<h2>{label} test {esc(test['tested_date'])}</h2>"
                f"<input type='hidden' name='form' value='{form}'>"
                f"<input type='hidden' name='test_id' "
                f"value='{test['id']}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                f"<button>{label} test</button></form>"
            )
        return self.html(f"{item['item_id']} — GFCI / assured grounding", body)

    def _gfci_refusal(self, item: Row, errors: list[str]) -> Response:
        return self.html(
            "GFCI item",
            self.errors_block(errors)
            + f"<p><a href='/gfci/{item['id']}'>Back to item</a></p>",
        )
