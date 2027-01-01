"""Printable scaffold tag cards over the tag register.

29 CFR 1926.451(f)(3) requires scaffolds and scaffold
components to be inspected for visible defects by a competent
person before each work shift and after any occurrence that
could affect structural integrity; a competent person is one
capable of identifying existing and predictable hazards and
authorized to take prompt corrective measures (1926.32(f))
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.451
and https://www.ecfr.gov/current/title-29/section-1926.32).
No paragraph requires a tag or sets a tag-validity interval,
so the card wording is derived only from what the register
already holds: the latest standing inspection and the
inspection interval in days the manager entered for that
scaffold. A card never replaces the before-shift inspection,
and a withdrawn scaffold is named withdrawn, never shown as
a usable tag.
"""

import csv
import io
from datetime import date
from decimal import Decimal

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .scaffolds_actions import next_due, scaffold_status

WORDING = {
    "in service": "IN SERVICE",
    "due today": "INSPECTION DUE TODAY",
    "overdue": "INSPECTION OVERDUE",
    "do not use": "DO NOT USE",
    "never inspected": "NOT YET INSPECTED",
    "withdrawn": "WITHDRAWN",
}

ORDER = {
    "do not use": 0,
    "overdue": 1,
    "due today": 2,
    "never inspected": 3,
    "in service": 4,
    "withdrawn": 5,
}


class ScaffoldTagsMixin(PageMixin):
    # ScaffoldsMixin provides these; declared for the checker.
    def _scaffold(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _scaffold_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _scaffold_latest(self, conn: Connection, scaffold_pk: object) -> Row | None:
        raise NotImplementedError

    def _tag_card(self, scaffold: Row, latest: Row | None, today: str) -> str:
        status = scaffold_status(scaffold, latest, today)
        due = next_due(scaffold, latest)
        timing = ""
        if status == "overdue":
            days = (date.fromisoformat(today) - date.fromisoformat(due)).days
            timing = f" — overdue by {days} days"
        elif status == "in service" and due != "after 9999-12-31":
            days = (date.fromisoformat(due) - date.fromisoformat(today)).days
            timing = f" — {days} days remaining"
        if latest is None:
            last = "Last inspection: none recorded yet"
        else:
            last = (
                f"Last inspection: {esc(latest['inspected_date'])} "
                f"{esc(latest['result'])} by "
                f"{esc(latest['competent_person'])}: "
                f"{esc(latest['findings'])}"
            )
        withdrawn = ""
        if status == "withdrawn":
            withdrawn = f"<br>Withdrawn: {esc(scaffold['withdraw_reason'])}"
        return (
            "<div class='card'>"
            f"<h2>{WORDING[status]}</h2>"
            f"<p><b>{esc(scaffold['tag_id'])}</b> — "
            f"{esc(scaffold['location'])}<br>"
            f"Site: {esc(scaffold['site_name'])}<br>"
            f"Description: {esc(scaffold['description'])}<br>"
            f"Erected: {esc(scaffold['erected_date'])}<br>"
            f"Competent person: {esc(scaffold['competent_person'])}<br>"
            f"{last}<br>"
            f"Next inspection due: {due}{timing} "
            f"(every {scaffold['inspection_interval_days']} days "
            "as entered)"
            f"{withdrawn}<br>"
            f"Tag as of {today}. This tag does not replace the "
            "competent-person inspection before each work shift."
            "</p></div>"
        )

    def scaffold_tags(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        entries = [
            (r, self._scaffold_latest(conn, r["id"])) for r in self._scaffold_rows(conn)
        ]
        live = [(r, latest) for r, latest in entries if not r["withdrawn"]]
        withdrawn = [(r, latest) for r, latest in entries if r["withdrawn"]]
        counts = {status: 0 for status in WORDING}
        for r, latest in live:
            counts[scaffold_status(r, latest, today)] += 1
        if live:
            share = f"{Decimal(counts['in service']) * 100 / Decimal(len(live)):.2f}%"
        else:
            share = "undefined"
        live.sort(
            key=lambda e: (
                ORDER[scaffold_status(e[0], e[1], today)],
                str(e[0]["tag_id"]).lower(),
            )
        )
        cards = "".join(self._tag_card(r, latest, today) for r, latest in live)
        withdrawn_html = ""
        if withdrawn:
            items = "".join(
                f"<li><a href='/scaffolds/{r['id']}/tag'>"
                f"{esc(r['tag_id'])}</a> {esc(r['location'])} — "
                f"withdrawn: {esc(r['withdraw_reason'])}</li>"
                for r, _latest in withdrawn
            )
            withdrawn_html = "<h2>Withdrawn — no usable tag</h2><ul>" + items + "</ul>"
        body = (
            "<h1>Scaffold tag cards</h1>"
            "<p>Printable tag for each live scaffold, wording from "
            "its latest standing inspection and the interval you "
            "entered. Print before the shift; a tag does not "
            "replace the competent-person inspection before each "
            "work shift.</p>"
            f"<div class='card'>Live tags: {len(live)} · "
            f"in service: {counts['in service']} · "
            f"due today: {counts['due today']} · "
            f"overdue: {counts['overdue']} · "
            f"do not use: {counts['do not use']} · "
            f"never inspected: {counts['never inspected']} · "
            f"withdrawn: {len(withdrawn)} · "
            f"in-service share of live tags: {share} "
            f"(as of {today})</div>"
            "<p><a href='/scaffolds'>Scaffold tag register</a> · "
            "<a href='/scaffold-tags.csv'>Export CSV</a></p>" + cards + withdrawn_html
        )
        return self.html("Scaffold tag cards", body)

    def scaffold_tag_card(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        scaffold = self._scaffold(conn, pk)
        if scaffold is None:
            return self.html(
                "Scaffold tag",
                "<h1>Not found</h1><p>No scaffold with that tag "
                "record; check the tag ID on the register.</p>",
                "404 Not Found",
            )
        today = self.today_fn().isoformat()
        latest = self._scaffold_latest(conn, scaffold["id"])
        body = (
            self._tag_card(scaffold, latest, today)
            + f"<p><a href='/scaffolds/{scaffold['id']}'>"
            "Scaffold record</a> · "
            "<a href='/scaffold-tags'>All tag cards</a></p>"
        )
        return self.html(f"{scaffold['tag_id']} — scaffold tag", body)

    def scaffold_tags_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "tag_id",
                "site",
                "location",
                "competent_person",
                "erected_date",
                "status",
                "card_wording",
                "last_inspection_date",
                "last_result",
                "next_inspection_due",
                "correction_note",
            ]
        )
        for r in self._scaffold_rows(conn):
            latest = self._scaffold_latest(conn, r["id"])
            status = scaffold_status(r, latest, today)
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["tag_id"],
                        r["site_name"] or "",
                        r["location"],
                        r["competent_person"],
                        r["erected_date"],
                        status,
                        WORDING[status],
                        latest["inspected_date"] if latest else "",
                        latest["result"] if latest else "",
                        next_due(r, latest),
                        r["correction_note"],
                    )
                ]
            )
        return self.download("scaffold-tags.csv", out.getvalue())
