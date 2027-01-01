"""Rendering the owner monthly report."""

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from ..forms import CERTIFIED_TOTAL_KEYS
from ..forms_tables import display_hours
from .common import esc
from .reports_common import Payload, ReportsBaseMixin, figures_table


class ReportsOwnerRenderMixin(ReportsBaseMixin):
    def _owner_flat(self, payload: Payload) -> dict[str, str]:
        flat: dict[str, str] = {}
        hours_label = display_hours if "hours_display" in payload else str

        def add(
            prefix: str, figures: Mapping[str, Any], trir_count: int | None
        ) -> None:
            for key in ("hours", *CERTIFIED_TOTAL_KEYS, "dart_cases"):
                flat[f"{prefix} {key}"] = (
                    hours_label(figures[key])
                    if key == "hours"
                    else str(figures.get(key, ""))
                )
            hours = Decimal(str(figures.get("hours", "0")))
            flat[f"{prefix} TRIR"] = (
                self._rate_text(trir_count, hours)
                if trir_count is not None
                else "both labelled rates"
            )
            flat[f"{prefix} DART rate"] = self._rate_text(figures["dart_cases"], hours)

        add("Combined", payload["combined"], payload.get("trir_count"))
        for s in payload["sites"]:
            add(s["name"], s["figures"], s.get("trir_count"))
        # Allocation components: allocated (hours above) +
        # unallocated + outside = hours in entries overlapping
        # the period (each such entry counted in full).
        if any("unallocated_hours" in s for s in payload["sites"]):
            for prefix, sites in (
                ("Combined", payload["sites"]),
                *[(s["name"], [s]) for s in payload["sites"]],
            ):
                unallocated = sum(
                    (Decimal(s.get("unallocated_hours", "0")) for s in sites),
                    Decimal(0),
                )
                outside = sum(
                    (Decimal(s.get("outside_hours", "0")) for s in sites), Decimal(0)
                )
                # Earlier copies used overlapping_hours for the same total.
                total = sum(
                    (
                        Decimal(
                            s.get(
                                "entry_hours_overlapping_period",
                                s.get("overlapping_hours", "0"),
                            )
                        )
                        for s in sites
                    ),
                    Decimal(0),
                )
                if "hours_display" in payload:
                    allocated = sum(
                        (Decimal(str(s["figures"]["hours"])) for s in sites), Decimal(0)
                    )
                    entries, _, inside, remainder = self._printed_hours(
                        total, allocated, unallocated, outside
                    )
                else:
                    entries, inside, remainder = (
                        str(total),
                        str(unallocated),
                        str(outside),
                    )
                flat[f"{prefix} unallocated_hours"] = inside
                flat[f"{prefix} outside_period_hours"] = remainder
                flat[f"{prefix} hours_in_entries_overlapping_period"] = entries
        flat["Inspections in period"] = str(len(payload["inspections"]))
        comp = payload.get("inspection_completion")
        if comp:
            flat["Inspection completion"] = comp["text"]
            flat["Inspection completion done"] = str(comp["done"])
            flat["Inspection completion denominator"] = str(comp["denominator"])
            flat["Inspection completion still_planned"] = str(
                comp.get("still_planned", "")
            )
        plan = payload.get("inspection_plan")
        if plan:
            flat["Inspection plan completion"] = plan["completion"]
            flat["Inspection plan on time"] = plan["on_time_pct"]
            flat["Inspection plan planned"] = str(plan["planned"])
            flat["Inspection plan cancelled"] = str(plan["cancelled"])
            flat["Inspection plan denominator"] = str(plan["denominator"])
            for key in (
                "on_time",
                "late",
                "missed",
                "overdue",
                "not_yet",
                "event",
                "completed",
            ):
                flat[f"Inspection plan {key}"] = str(plan.get(key, ""))
        breakdown = payload.get("inspection_breakdown")
        if breakdown:
            for kind, label in (("by_site", "site"), ("by_owner", "owner")):
                for group in breakdown[kind]:
                    name = group["site" if kind == "by_site" else "owner"]
                    prefix = f"Inspection breakdown {label} {name}"
                    flat[f"{prefix} completion"] = group["completion"]
                    flat[f"{prefix} on time"] = group["on_time_pct"]
                    flat[f"{prefix} planned"] = str(group["planned"])
                    flat[f"{prefix} denominator"] = str(group["denominator"])
                    flat[f"{prefix} missed"] = str(group["missed"])
                    flat[f"{prefix} late"] = str(group["late"])
                    flat[f"{prefix} cancelled"] = str(group["cancelled"])
                    for key in ("on_time", "overdue", "not_yet", "event", "completed"):
                        flat[f"{prefix} {key}"] = str(group.get(key, ""))
            for kind in ("missed", "late", "cancelled"):
                flat[f"Inspection breakdown {kind} count"] = str(len(breakdown[kind]))
                for n, r in enumerate(breakdown[kind], start=1):
                    detail = (
                        f"completed {r['completed_date']}"
                        if kind == "late"
                        else r["cancel_reason"]
                        if kind == "cancelled"
                        else ""
                    )
                    flat[f"Inspection breakdown {kind} {n}"] = (
                        f"{r['site']} | {r['area']} | {r['title']} | "
                        f"due {r['due_date']} | owner {r['owner']}"
                        + (f" | {detail}" if detail else "")
                    )
        companies = payload.get("companies")
        if companies:
            for row in companies["rows"]:
                add(f"Company {row['name']}", row["figures"], row.get("trir_count"))
                flat[f"Company {row['name']} workers"] = str(row["workers"])
                flat[f"Company {row['name']} permits"] = str(row.get("permits", ""))
                flat[f"Company {row['name']} training"] = str(row.get("training", ""))
            subtotal = "All subcontractor companies (subtotal - do not add)"
            add(
                subtotal,
                companies["all_subcontractors"]["figures"],
                companies["all_subcontractors"].get("trir_count"),
            )
            flat[f"{subtotal} workers"] = str(
                companies["all_subcontractors"]["workers"]
            )
            flat[f"{subtotal} permits"] = str(
                companies["all_subcontractors"].get("permits", "")
            )
            flat[f"{subtotal} training"] = str(
                companies["all_subcontractors"].get("training", "")
            )
            add(
                "No company assigned",
                companies["unassigned"]["figures"],
                companies["unassigned"].get("trir_count"),
            )
            flat["No company assigned workers"] = str(
                companies["unassigned"]["workers"]
            )
            flat["No company assigned permits"] = str(
                companies["unassigned"].get("permits", "")
            )
            flat["No company assigned training"] = str(
                companies["unassigned"].get("training", "")
            )
            add(
                "Main total counted once",
                companies["total"]["figures"],
                companies["total"].get("trir_count"),
            )
            flat["Main total counted once workers"] = str(companies["total"]["workers"])
            flat["Main total counted once permits"] = str(
                companies["total"].get("permits", "")
            )
            flat["Main total counted once training"] = str(
                companies["total"].get("training", "")
            )
        counts = payload.get("recorded_counts")
        if counts:
            flat["Training records (all sites)"] = str(counts.get("training", ""))
            flat["Permits recorded (all sites)"] = str(counts.get("permits", ""))
        for title, text in payload.get("recorded_sections", []):
            flat[title] = text
        for key in ("open_start", "opened", "closed", "open_end"):
            flat[f"Actions {key}"] = str(payload["actions"][key])
        flat["Actions overdue"] = str(len(payload["actions"]["overdue"]))
        return flat

    def _owner_body(
        self,
        payload: Payload,
        heading: str,
        meta: str = "",
        diff: tuple[list[tuple[str, str, str]], list[str]] | None = None,
    ) -> str:
        body = f"<h1>{esc(heading)}</h1>{meta}"
        body += (
            f"<p>Report <b>{esc(payload['identity'])}</b> · "
            f"{esc(payload['start'])} to {esc(payload['end'])} · "
            f"scope {esc(payload['scope_name'])}. This owner "
            "monthly report is not the OSHA 300A summary "
            "(1904.32, https://www.osha.gov/laws-regs/regulations/"
            "standardnumber/1904/1904.32) and is never signed "
            "as one. Case counts and case numbers only — no "
            "privacy-case name (1904.29(b)(6)–(9)).</p>"
        )
        for w in payload["warnings"]:
            body += f"<div class='warn'><b>Warning:</b> {esc(w)}</div>"
        body += figures_table(
            "All sites in scope combined",
            payload["combined"],
            payload["trir_count"],
            payload["trir_label"],
            legacy="hours_display" not in payload,
        )
        for s in payload["sites"]:
            body += figures_table(
                s["name"],
                s["figures"],
                s.get("trir_count"),
                s.get("trir_label", ""),
                legacy="hours_display" not in payload,
            )
            if Decimal(str(s["figures"]["hours"])) <= 0:
                body += (
                    "<p class='warn'>Rate not computed — no "
                    "hours recorded for this site in the "
                    "period.</p>"
                )
        insp = "".join(
            f"<tr><td>{esc(i['inspection_date'])}</td>"
            f"<td>{esc(i['site'])}</td><td>{esc(i['area'])}</td>"
            f"<td>{esc(i['status'])}</td></tr>"
            for i in payload["inspections"]
        )
        comp = payload.get("inspection_completion")
        plan = payload.get("inspection_plan")
        if comp:
            insp_note = (
                f"<p><b>Inspection completion: {esc(comp['text'])}"
                f"</b> — done {comp['done']} of "
                f"{comp['denominator']} planned rounds in period "
                f"(done {comp['done']} + still planned "
                f"{comp['still_planned']}); denominator "
                f"{comp['denominator']}.</p>"
            )
            if plan:
                insp_note += (
                    f"<p>Inspection plan completion: "
                    f"{esc(plan['completion'])}; on time "
                    f"{esc(plan['on_time_pct'])}. Planned "
                    f"{plan['planned']} = {plan['on_time']} + "
                    f"{plan['late']} + {plan['missed']} + "
                    f"{plan['overdue']} + {plan['not_yet']} + "
                    f"{plan['cancelled']} (on time + late + missed + "
                    f"overdue-not-yet-decided + not yet due + "
                    f"cancelled-with-reason); denominator "
                    f"{plan['denominator']} (planned "
                    f"{plan['planned']} - cancelled "
                    f"{plan['cancelled']}); event-triggered "
                    f"{plan['event']} (subset of planned "
                    f"{plan['planned']} - do not add).</p>"
                )
            insp_note += "<p class='small'>Current round versions only.</p>"
        else:
            # Issued before this figure existed: face unchanged.
            insp_note = (
                "<p class='small'>Current round versions "
                "only; planned-occurrence completion needs "
                "the inspection plan and is not invented "
                "here.</p>"
            )
        breakdown = payload.get("inspection_breakdown")
        breakdown_html = ""
        if breakdown:

            def _group_line(name: str, g: Mapping[str, Any]) -> str:
                return (
                    f"<p>{esc(name)}: completion "
                    f"{esc(g['completion'])}; on time "
                    f"{esc(g['on_time_pct'])}; planned "
                    f"{g['planned']} = {g['on_time']} + {g['late']} "
                    f"+ {g['missed']} + {g['overdue']} + "
                    f"{g['not_yet']} + {g['cancelled']} (on time + "
                    f"late + missed + overdue-not-yet-decided + "
                    f"not yet due + cancelled-with-reason); "
                    f"denominator {g['denominator']} (planned "
                    f"{g['planned']} - cancelled "
                    f"{g['cancelled']}); event-triggered "
                    f"{g.get('event', 0)} (subset of planned - "
                    f"do not add).</p>"
                )

            breakdown_html += "<h3>Inspection breakdown by site</h3>"
            breakdown_html += (
                "".join(_group_line(g["site"], g) for g in breakdown["by_site"])
                or "<p>None.</p>"
            )
            breakdown_html += (
                "<h3>Inspection breakdown by owner</h3>"
                "<p class='small'>Owner as recorded on the plan item "
                "(person or company as entered).</p>"
            )
            breakdown_html += (
                "".join(_group_line(g["owner"], g) for g in breakdown["by_owner"])
                or "<p>None.</p>"
            )
            for kind, group_heading in (
                ("missed", "Missed inspections"),
                ("late", "Late inspections"),
                ("cancelled", "Cancelled inspections"),
            ):
                rows = ""
                for r in breakdown[kind]:
                    detail = ""
                    if kind == "late":
                        detail = f"completed {r['completed_date']}"
                    elif kind == "cancelled":
                        detail = r["cancel_reason"]
                    rows += (
                        f"<tr><td>{esc(r['site'])}</td>"
                        f"<td>{esc(r['area'])}</td>"
                        f"<td>{esc(r['title'])}</td>"
                        f"<td>{esc(r['due_date'])}</td>"
                        f"<td>{esc(r['owner'])}</td>"
                        f"<td>{esc(detail)}</td></tr>"
                    )
                breakdown_html += (
                    f"<h3>{group_heading}: {len(breakdown[kind])}</h3>"
                    + (f"<table>{rows}</table>" if rows else "<p>None.</p>")
                )
        body += (
            f"<div class='card'><h2>Inspections in period: "
            f"{len(payload['inspections'])}</h2><table>{insp}"
            f"</table>{insp_note}{breakdown_html}</div>"
        )
        act = payload["actions"]
        overdue_rows = "".join(
            f"<tr><td>{esc(a['title'])}</td><td>{esc(a['site'])}</td>"
            f"<td>{esc(a['owner'])}</td><td>{esc(a['due_date'])}</td>"
            "</tr>"
            for a in act["overdue"]
        )
        body += (
            f"<div class='card'><h2>Corrective actions</h2>"
            f"<p>Open at period start {act['open_start']} + "
            f"opened {act['opened']} − closed {act['closed']} "
            f"= open at period end {act['open_end']}; overdue "
            f"{len(act['overdue'])}.</p><table>{overdue_rows}"
            "</table></div>"
        )
        if payload.get("companies"):
            body += self._companies_html(
                payload["companies"],
                "Subcontractor companies — hours, cases and rates by company",
                "all sites"
                if payload.get("scope_name") in ("ALL", "", None)
                else f"{payload['scope_name']} site",
                legacy="hours_display" not in payload,
            )
        for title, text in payload.get("recorded_sections", []):
            body += f"<div class='card'><h2>{esc(title)}</h2><p>{esc(text)}</p></div>"
        for section in payload["not_recorded"]:
            body += (
                f"<div class='card'><h2>{esc(section)}</h2>"
                "<p>Not recorded in Siteward yet — no figure "
                "is invented for this section.</p></div>"
            )
        if payload.get("narrative"):
            body += (
                f"<div class='card'><h2>Manager narrative</h2>"
                f"<p>{esc(payload['narrative'])}</p></div>"
            )
        if diff is not None:
            changed, unchanged = diff
            rows = "".join(
                f"<tr><td>{esc(k)}</td><td>{esc(old)}</td><td>{esc(new)}</td></tr>"
                for k, old, new in changed
            )
            body += (
                "<div class='card'><h2>Correction diff</h2>"
                f"<table><tr><th>Figure</th><th>Was</th>"
                f"<th>Now</th></tr>{rows}</table>"
                f"<p>Unchanged figures: {esc(', '.join(unchanged))}"
                "</p></div>"
            )
        return body

    @staticmethod
    def _csv_safe(text: str) -> str:
        """Neutralise spreadsheet formulas: a field starting with
        = + - @ (or tab/CR) gets a leading apostrophe, unless it is
        a plain number."""
        text = str(text)
        if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
            try:
                float(text)
            except ValueError:
                return "'" + text
        return text

    def _owner_csv(self, payload: Payload) -> str:
        lines = ["report,period_start,period_end,scope,figure,value"]
        for key, value in self._owner_flat(payload).items():
            # Quote only when needed (named lists can carry commas in
            # a cancel reason) so pre-existing lines stay byte-identical.
            value = self._csv_safe(value)
            if any(ch in str(value) for ch in ',"\n'):
                value = '"' + str(value).replace('"', '""') + '"'
            key = self._csv_safe(str(key).replace('"', '""'))
            identity = self._csv_safe(str(payload["identity"]).replace('"', '""'))
            scope = self._csv_safe(str(payload["scope_name"]).replace('"', '""'))
            lines.append(
                f'"{identity}",{payload["start"]},'
                f'{payload["end"]},"{scope}",'
                f'"{key}",{value}'
            )
        return "\n".join(lines) + "\n"
