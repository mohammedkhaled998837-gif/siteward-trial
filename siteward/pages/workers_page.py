"""Workers list page."""

from typing import TYPE_CHECKING
from urllib.parse import quote

from .common import Connection, Fields, Files, PageMixin, Response, esc


class WorkersPageMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by CorrectRecordsMixin in the combined app.
        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def workers(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        rows = "".join(
            f"<tr><td><a href='/workers/{quote(w['employee_id'], safe='')}'>"
            f"{esc(w['employee_id'])}</a></td><td>{esc(w['full_name'])}</td>"
            f"<td>{esc(w['job_title'])}</td><td>{esc(w['site_name'] or '')}</td>"
            f"<td>{esc(w['hire_date'])}</td><td>{esc(w['employment_type'])}</td>"
            f"<td>{esc(w['company_name'] or '(no company assigned)')}</td>"
            f"<td>{esc(w['day_to_day_supervised'])}</td></tr>"
            for w in conn.execute(
                "SELECT w.*, s.name site_name, c.name company_name "
                "FROM workers w LEFT JOIN sites s ON s.id=w.site_id "
                "LEFT JOIN companies c ON c.id=w.company_id "
                "ORDER BY w.full_name"
            )
        )
        body = (
            "<h1>Workers</h1><div class='card'><table><tr><th>ID</th>"
            "<th>Name</th><th>Job title</th><th>Site</th><th>Hire date</th>"
            "<th>Employment type</th><th>Company</th>"
            "<th>Day-to-day supervised</th></tr>"
            f"{rows}</table></div>"
            "<p><a href='/import'>Import roster / hours</a> · "
            "<a href='/companies'>Companies</a> · "
            "<a href='/hours'>Correct hours entries</a></p>"
        )
        return self.html("Workers", body)
