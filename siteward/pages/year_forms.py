"""Printable OSHA 300 Log and 300A Summary pages."""

from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import cast

from .. import forms as formlib
from .. import rules, store
from ..forms_tables import display_hours
from .common import Connection, Fields, Files, Response, Row, esc
from .year_form300 import YearForm300Mixin
from .year_forms_helpers import YearFormsHelpersMixin

# Typed views of helpers not annotated in their own modules yet;
# each signature is the one the helper implements.

certified_snapshot = cast(
    Callable[[Mapping[str, int], str, str], str], formlib.certified_snapshot
)
parse_certified_snapshot = cast(
    Callable[[str], dict[str, object] | None], formlib.parse_certified_snapshot
)
certified_differences = cast(
    Callable[[Mapping[str, object], Mapping[str, int], object, object], list[str]],
    formlib.certified_differences,
)
summary_field = cast(Callable[[Row | None, str], str], formlib.summary_field)
hours_total = cast(Callable[[Connection, str, str, object], Decimal], store.hours_total)


class YearFormsMixin(YearFormsHelpersMixin, YearForm300Mixin):
    def form_300a(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, site = self._year_site(conn, q)
        bad = self._bad_year(q) or self._bad_site(conn, q)
        if bad is not None:
            return bad
        if site is None:
            return self.html("Form 300A", "<p>Create a site first.</p>")
        if site["log_arrangement"] == "shared_log":
            return self.shared_log_refusal(conn, site, year, "OSHA Form 300A")
        if method == "POST" and f.get("form") not in (None, "", "clear"):
            # A typed form value that is not the clear form must
            # never fall through to certification in silence: the
            # manager did not submit the certification form.
            return self.html(
                "Form 300A",
                "<h1>OSHA Form 300A</h1>"
                + self.errors_block(
                    [
                        (
                            f"form '{f.get('form')}' is not a form on "
                            "this screen; the certification form sends "
                            "no form value and clearing sends 'clear'. "
                            "Nothing was certified or cleared."
                        )
                    ]
                ),
                "400 Bad Request",
            )
        if method == "POST" and f.get("form") == "clear":
            before = self._summary_row(conn, site["id"], year)
            conn.execute(
                "UPDATE annual_summaries SET certified_by='', "
                "certified_title='', certified_phone='', certified_date='', "
                "certified_snapshot='' "
                "WHERE site_id=? AND year=?",
                (site["id"], year),
            )
            store.audit(
                conn,
                "300A summary",
                f"{site['id']}/{year}",
                "certification cleared",
                "superseded certification: "
                + (
                    f"{before['certified_by']} "
                    f"({before['certified_title']}), "
                    f"phone {before['certified_phone']}, "
                    f"on {before['certified_date']}"
                    if before and before["certified_by"]
                    else "(none recorded)"
                ),
                on=self.today_fn(),
            )
            return self.redirect(f"/forms/300a?site={site['id']}&year={year}")
        if method == "POST":
            before = self._summary_row(conn, site["id"], year)
            change_reason = f.get("change_reason", "").strip()
            # Validate before storing or freezing into a
            # certification: the face and snapshot once showed
            # abc/-1000 under a certification. Every error is
            # named at once and nothing is saved.
            errors: list[str] = []
            # A summary for a year the establishment did not
            # operate (opened after that year ended, or closed
            # before it began — the year board's own definition)
            # is a wrong-year entry: saving or certifying it
            # freezes average employees and hours for a ghost
            # year while the real year's summary stays open.
            if str(site["opened_date"]) > f"{year}-12-31":
                errors.append(
                    f"{site['name']} opened {site['opened_date']}, after "
                    f"the {year} year ended; it did not operate in "
                    f"{year}, so no {year} summary is saved or "
                    "certified — check the year. Nothing was saved."
                )
            elif site["closed_date"] and str(site["closed_date"]) < f"{year}-01-01":
                errors.append(
                    f"{site['name']} closed {site['closed_date']}, before "
                    f"the {year} year began; it did not operate in "
                    f"{year}, so no {year} summary is saved or "
                    "certified — check the year. Nothing was saved."
                )
            # Arabic-Indic digits are stored canonically; a
            # superscript digit is refused by name, never a 500.
            avg = (
                formlib.canonical_whole_number(f.get("annual_average_employees", ""))
                or ""
            )
            hours = (
                formlib.canonical_whole_number(f.get("total_hours_worked", "")) or ""
            )
            for field in ("annual_average_employees", "total_hours_worked"):
                raw = f.get(field, "").strip()
                value = avg if field == "annual_average_employees" else hours
                if not raw:
                    errors.append(
                        f"{field} is empty; enter the whole number "
                        "you certify — it is never filled in for you."
                    )
                elif not value or int(value) == 0:
                    errors.append(
                        f"{field} '{raw[:40]}' is not a whole "
                        "number above zero (worksheet figures are "
                        "rounded up; no decimals, signs, or text)."
                    )
                elif len(value) > 12:
                    errors.append(
                        f"{field} is {len(value)} digits, over the "
                        "12-digit limit; check the figure."
                    )
            if (
                avg
                and hours
                and int(avg) > 0
                and len(avg) <= 12
                and len(hours) <= 12
                and int(hours) / int(avg) >= 8760
            ):
                errors.append(
                    "total_hours_worked divided by "
                    "annual_average_employees must be less than "
                    "8760 (ITA data-quality check); check both "
                    "figures."
                )
            cert = {
                key: f.get(key, "").strip()
                for key in (
                    "certified_by",
                    "certified_title",
                    "certified_phone",
                    "certified_date",
                )
            }
            for key in ("certified_by", "certified_title", "certified_phone"):
                control = self._control_char_error(key, f.get(key, ""))
                if control:
                    errors.append(control)
                if len(cert[key]) > 300:
                    errors.append(
                        f"{key} is {len(cert[key])} characters, "
                        "over the 300 limit; shorten it — nothing "
                        "is truncated for you."
                    )
            if any(cert.values()):
                for key, value in cert.items():
                    if not value:
                        errors.append(
                            f"{key} is empty; a certification "
                            "needs the certifier, title, phone, "
                            "and date together, or all four blank "
                            "for an uncertified draft."
                        )
            if cert["certified_date"]:
                if not self.valid_date(cert["certified_date"]):
                    errors.append(
                        f"certified_date "
                        f"'{cert['certified_date'][:40]}' is not a "
                        "valid date (YYYY-MM-DD)."
                    )
                elif cert["certified_date"] < f"{year}-01-01":
                    errors.append(
                        f"certified_date {cert['certified_date']} "
                        f"is before the {year} year it certifies."
                    )
                elif cert["certified_date"] > self.today_fn().isoformat():
                    # A certification is signed when it happens; the
                    # future-date horizon in Settings is for planned
                    # dates and never licenses a signature dated
                    # tomorrow.
                    errors.append(
                        f"certified_date {cert['certified_date']} "
                        f"is after today {self.today_fn().isoformat()}; "
                        "a certification is recorded on the day it is "
                        "signed — check the date."
                    )
            control = self._control_char_error(
                "change_reason", f.get("change_reason", "")
            )
            if control:
                errors.append(control)
            if len(change_reason) > formlib.CHANGE_REASON_LIMIT:
                errors.append(
                    f"change_reason is {len(change_reason)} "
                    f"characters, over the "
                    f"{formlib.CHANGE_REASON_LIMIT} limit in the "
                    "ITA specifications — shorten it; nothing is "
                    "truncated for you."
                )
            if errors:
                return self.html(
                    "Form 300A",
                    "<h1>OSHA Form 300A — not saved</h1>"
                    + self.errors_block(errors)
                    + f"<p><a href='/forms/300a?site={site['id']}"
                    f"&amp;year={year}'>Back to the 300A summary</a></p>",
                )
            # Saving with a certifier freezes the figures being
            # certified (totals now, entered average/hours); a later
            # case correction then marks the face stale instead of
            # silently changing it under this certification.
            totals_now = formlib.summary_totals(
                self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
            )
            snapshot = (
                formlib.certified_snapshot(
                    totals_now, avg, hours, self._imported_hours(conn, site, year)
                )
                if f.get("certified_by", "").strip()
                else ""
            )
            conn.execute(
                "INSERT INTO annual_summaries(site_id,year,"
                "annual_average_employees,total_hours_worked,certified_by,"
                "certified_title,certified_phone,certified_date,"
                "certified_snapshot,change_reason) "
                "VALUES(?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(site_id,year) DO UPDATE "
                "SET annual_average_employees=excluded.annual_average_employees,"
                "total_hours_worked=excluded.total_hours_worked,"
                "certified_by=excluded.certified_by,"
                "certified_title=excluded.certified_title,"
                "certified_phone=excluded.certified_phone,"
                "certified_date=excluded.certified_date,"
                "certified_snapshot=excluded.certified_snapshot,"
                "change_reason=excluded.change_reason",
                (
                    site["id"],
                    year,
                    avg,
                    hours,
                    f.get("certified_by", "").strip(),
                    f.get("certified_title", "").strip(),
                    f.get("certified_phone", "").strip(),
                    f.get("certified_date", "").strip(),
                    snapshot,
                    change_reason,
                ),
            )

            def was(key: str) -> str:
                return formlib.summary_field(before, key)

            store.audit(
                conn,
                "300A summary",
                f"{site['id']}/{year}",
                "edited",
                f"annual_average_employees "
                f"{was('annual_average_employees') or '(not entered)'} -> "
                f"{avg}; "
                f"total_hours_worked "
                f"{was('total_hours_worked') or '(not entered)'} -> "
                f"{hours}; "
                f"certified_by {was('certified_by') or '(not certified)'}"
                f" -> {f.get('certified_by', '').strip() or '(not certified)'}"
                f" ({was('certified_title')} -> "
                f"{f.get('certified_title', '').strip()}, phone "
                f"{was('certified_phone')} -> "
                f"{f.get('certified_phone', '').strip()}, date "
                f"{was('certified_date')} -> "
                f"{f.get('certified_date', '').strip()}); "
                f"certified totals {was('certified_snapshot') or '(none)'}"
                f" -> {snapshot or '(none)'}; "
                f"change_reason {was('change_reason') or '(blank)'}"
                f" -> {change_reason or '(blank)'}",
                on=self.today_fn(),
            )
            return self.redirect(f"/forms/300a?site={site['id']}&year={year}")
        cases = self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
        totals = formlib.summary_totals(cases)
        summary = self._summary_row(conn, site["id"], year)
        imported_parts = self._imported_hours_parts(conn, site, year)
        imported_hours = sum((part for _name, part in imported_parts), Decimal(0))
        imported_components = " + ".join(
            f"{esc(name)}: {display_hours(part)}" for name, part in imported_parts
        )
        avg = summary["annual_average_employees"] if summary else ""
        hours = summary["total_hours_worked"] if summary else ""
        company = store.get_setting(conn, "company_name")
        body = f"""
        <h1>OSHA Form 300A — Summary of Work-Related Injuries and Illnesses</h1>
        <p>{esc(company)} · Establishment: {esc(site["name"])},
        {esc(site["street_address"])}, {esc(site["city"])}, {esc(site["state"])}
        {esc(site["zip"])} · Industry: {esc(site["industry_description"])}
        · NAICS {esc(site["naics_code"])} · Year: {year}</p>
        <div class='card'><h2>Number of cases</h2><table>
        <tr><th>(G) Total deaths</th><td>{totals["G"]}</td>
        <th>(H) Cases with days away</th><td>{totals["H"]}</td></tr>
        <tr><th>(I) Cases with job transfer/restriction</th><td>{totals["I"]}</td>
        <th>(J) Other recordable cases</th><td>{totals["J"]}</td></tr></table>
        <h2>Number of days</h2><table>
        <tr><th>(K) Total days away</th><td>{totals["K"]}</td>
        <th>(L) Total days restricted/transferred</th>
        <td>{totals["L"]}</td></tr></table>
        <h2>Injury and illness types</h2><table>
        <tr><th>(M1) Injuries</th><td>{totals["M1"]}</td>
        <th>(M2) Skin disorders</th><td>{totals["M2"]}</td>
        <th>(M3) Respiratory conditions</th><td>{totals["M3"]}</td></tr>
        <tr><th>(M4) Poisonings</th><td>{totals["M4"]}</td>
        <th>(M5) Hearing loss</th><td>{totals["M5"]}</td>
        <th>(M6) All other illnesses</th><td>{totals["M6"]}</td></tr></table>
        <p>Annual average employees: <b>{esc(avg) or "(not entered)"}</b> ·
        Total hours worked: <b>{esc(hours) or "(not entered)"}</b>
        (imported hours for {year} on this log: {imported_components}
        = {display_hours(imported_hours)}; add the site components, do not add
        the total again)</p>
        <p>Post this Summary page from February 1 to April 30 of the year
        following the year covered by the form. All establishments covered
        by Part 1904 must complete this Summary page, even if no
        work-related injuries or illnesses occurred during the year.</p>
        <p>Employees, former employees, and their representatives have the
        right to review the OSHA Form 300 in its entirety. They also have
        limited access to the OSHA Form 301 or its equivalent. See 29 CFR
        Part 1904.35, in OSHA's recordkeeping rule, for further details on
        the access provisions for these forms.</p>
        <p><b>Knowingly falsifying this document may result in a fine.</b>
        I certify that I have examined this document and that to the best
        of my knowledge the entries are true, accurate, and complete.</p>
        </div>"""
        if summary and summary["certified_by"]:
            certifier = (
                f"{esc(summary['certified_by'])}"
                f" ({esc(summary['certified_title'])})"
                + (
                    f", phone {esc(summary['certified_phone'])}"
                    if summary["certified_phone"]
                    else ", phone (not entered)"
                )
                + f", on {esc(summary['certified_date'])}"
            )
            frozen = formlib.parse_certified_snapshot(
                formlib.summary_field(summary, "certified_snapshot")
            )
            diffs = (
                formlib.certified_differences(
                    frozen, totals, avg, hours, imported_hours
                )
                if frozen
                else None
            )
            if diffs and frozen is not None:
                as_certified = " ".join(
                    f"{key}={frozen[key]}" for key in formlib.CERTIFIED_TOTAL_KEYS
                )
                body += (
                    "<div class='warn'><b>Changed since certification "
                    "— this summary is stale until re-certified.</b> "
                    f"It was certified by {certifier} with "
                    f"{esc(as_certified)}, annual average employees "
                    f"{esc(frozen['annual_average_employees'])}, "
                    f"total hours worked "
                    f"{esc(frozen['total_hours_worked'])}. "
                    "The figures above are current, not the certified "
                    "figures; they differ: " + esc("; ".join(diffs)) + ". "
                    "Do not post or submit this as the certified "
                    "summary — re-certify below (a company executive, "
                    "1904.32) and, if resubmitting to ITA, state the "
                    "change_reason there.</div>"
                )
            elif frozen is None:
                body += (
                    "<div class='warn'><b>Changed since certification "
                    "cannot be checked — treat this summary as stale "
                    "until re-certified.</b> "
                    f"It was certified by {certifier}, but no "
                    "certified totals were recorded with that "
                    "certification, so the figures above cannot be "
                    "shown to be the certified figures. Re-certify "
                    "below (a company executive, 1904.32) to freeze "
                    "the current figures as certified.</div>"
                )
            else:
                body += (
                    f"<div class='ok'>Certified by {certifier}. "
                    "Post this summary "
                    f"February 1 to April 30, {year + 1} "
                    "(1904.32).</div>"
                )
        else:
            body += (
                "<div class='warn'>Not yet certified. A company "
                "executive must certify the summary, and it must be "
                f"posted February 1 to April 30, {year + 1} — even if "
                "there were no recordable cases (1904.32).</div>"
            )
        certified_by = esc(summary["certified_by"]) if summary else ""
        certified_title = esc(summary["certified_title"]) if summary else ""
        certified_phone = esc(summary["certified_phone"]) if summary else ""
        body += f"""
        <form method='post' class='card noprint'>
        <h2>Employment information and certification</h2>
        <label>Annual average number of employees</label>
        <input name='annual_average_employees' value='{esc(avg)}' required>
        <label>Total hours worked by all employees in {year}</label>
        <input name='total_hours_worked' value='{esc(hours)}' required>
        <p class='small'>Imported hours for the year: {imported_components}
        = {display_hours(imported_hours)} in total;
        enter the figure you certify. Annual average employees: sum of
        employees paid in each pay period divided by the number of pay
        periods, rounded up. Total hours: hours actually worked (exclude
        vacation, sick leave and holidays), rounded up to a whole number
        (<a href='{rules.FORMS_PACKAGE}'>OSHA forms package
        worksheet</a>).</p>
        <label>Certified by (company executive)</label>
        <input name='certified_by' value='{certified_by}'>
        <label>Title</label>
        <input name='certified_title' value='{certified_title}'>
        <label>Phone</label>
        <input name='certified_phone' value='{certified_phone}'>
        <label>Date certified</label>
        <input type='date' name='certified_date'
        value='{esc(summary["certified_date"]) if summary else ""}'>
        <label>ITA change_reason (resubmission only)</label>
        <input name='change_reason'
        value='{esc(formlib.summary_field(summary, "change_reason"))}'>
        <p class='small'>Why this summary is being resubmitted to
        OSHA's Injury Tracking Application, in your words — it goes
        in the ITA 300A CSV <code>change_reason</code> column
        (optional, at most {formlib.CHANGE_REASON_LIMIT} characters;
        over that, saving is refused and nothing is truncated).
        Leave it blank for a first submission; Siteward never
        invents it (<a href='{rules.ITA_CSV_SPEC}'>OSHA ITA CSV
        specifications</a>). Saving with a certifier above
        re-certifies the current figures.</p>
        <button>Save summary</button></form>
        <form method='post' class='noprint'>
        <input type='hidden' name='form' value='clear'>
        <button>Clear certification</button></form>
        <p class='small'>Sources: <a href='{rules.OSHA_FORMS}'>OSHA forms</a>,
        <a href='{rules.SUBPART_D}'>1904.32 (annual summary)</a>.</p>
        <p class='noprint'><button onclick='window.print()'>Print</button></p>"""
        return self.html("Form 300A", body)
