"""Import landing page: roster and hours CSV upload forms."""

from .. import store
from .common import Connection, Fields, Files, Response, esc
from .workers_page import WorkersPageMixin


class ImportsPageMixin(WorkersPageMixin):
    def import_page(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        grain = store.get_setting(conn, "hours_grain")
        hours_cols = (
            "employee_id, site, period_start, period_end, hours_worked"
            if grain == "worker"
            else "site, period_start, period_end, hours_worked"
        )
        body = "<h1>Import roster and hours</h1>" + self.setup_warnings(conn)
        body += f"""
        <div class='card'><h2>Worker roster (CSV)</h2>
        <p>Columns: <code>employee_id, full_name, job_title, site, hire_date,
        employment_type</code> and optionally <code>date_of_birth, sex,
        address, day_to_day_supervised, company</code>. The site must match
        a site you created, and <code>company</code>, when the column is
        present, must name a company you created on the
        <a href='/companies'>Companies</a> screen (your own company for
        employees, a subcontractor company for subcontractor workers) —
        an unknown or empty company cell is an error by line, never
        guessed. Re-importing updates workers by employee_id.</p>
        <form method='post' action='/import/roster' enctype='multipart/form-data'>
        <label>File encoding (Excel on Windows often saves Arabic as
        Windows-1256)</label>
        <select name='encoding' required>
          <option value=''>— choose —</option>
          <option value='utf-8'>UTF-8</option>
          <option value='windows-1256'>Windows-1256</option>
        </select>
        <input type='file' name='file' accept='.csv' required>
        <button>Import roster</button></form></div>
        <div class='card'><h2>Hours worked (CSV)</h2>
        <p>Columns: <code>{hours_cols}</code>. Hours are the denominator of
        TRIR/DART and the total-hours figure on the 300A, so they are
        imported, not typed from memory.</p>
        <form method='post' action='/import/hours' enctype='multipart/form-data'>
        <label>File encoding (Excel on Windows often saves Arabic as
        Windows-1256)</label>
        <select name='encoding' required>
          <option value=''>— choose —</option>
          <option value='utf-8'>UTF-8</option>
          <option value='windows-1256'>Windows-1256</option>
        </select>
        <input type='file' name='file' accept='.csv' required>
        <button>Import hours</button></form></div>
        <p class='small'>The whole file is checked first and every error is
        reported at once with its line number. A file with errors imports
        nothing unless you explicitly confirm importing only the valid rows.
        Applying the same file twice is rejected by its content hash.</p>"""
        batches = conn.execute(
            "SELECT * FROM applied_files ORDER BY id DESC LIMIT 50"
        ).fetchall()
        batches_total = conn.execute("SELECT COUNT(*) FROM applied_files").fetchone()[0]
        if batches:
            rows = ""
            for b in batches:
                state = (
                    f"reversed {esc(b['reversed_date'])}"
                    if b["reversed_date"]
                    else "applied"
                )
                reverse = (
                    ""
                    if b["reversed_date"]
                    else f"<form method='post' "
                    f"action='/import/batch/{b['id']}/reverse'>"
                    "<button>Reverse batch</button></form>"
                )
                rows += (
                    f"<tr><td>#{b['id']}</td><td>{esc(b['kind'])}</td>"
                    f"<td>{esc(b['filename'])}</td>"
                    f"<td>{esc(b['applied_date'])}</td>"
                    f"<td>{b['rows_imported']}</td><td>{state}</td>"
                    f"<td>{reverse}</td></tr>"
                )
            truncated = (
                f"<p class='small'>Showing latest 50 of {batches_total} "
                "import batches; older batches are not shown.</p>"
                if batches_total > 50
                else ""
            )
            body += (
                "<div class='card'><h2>Import batches</h2>" + truncated + "<table>"
                "<tr><th>Batch</th><th>Kind</th><th>File</th><th>Date</th>"
                "<th>Rows</th><th>Status</th><th></th></tr>"
                f"{rows}</table></div>"
            )
        return self.html("Import", body)
