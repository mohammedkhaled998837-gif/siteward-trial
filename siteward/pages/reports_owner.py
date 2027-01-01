"""Owner monthly report figures."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from .. import forms as formlib
from .common import Connection
from .reports_common import Payload, ReportsBaseMixin, plan_summary, sum_figures


class ReportsOwnerMixin(ReportsBaseMixin):
    def _owner_bounds(self, month: str) -> tuple[str | None, str | None]:
        # Read each part canonically: bare int() silently accepts
        # spellings like "2_27" (year 227) or "+4" for a month the
        # manager never typed. Arabic-Indic digits still read
        # canonically, as elsewhere.
        parts = month.split("-") if isinstance(month, str) else []
        if len(parts) != 2:
            return None, None
        year_text = formlib.canonical_whole_number(parts[0])
        mon_text = formlib.canonical_whole_number(parts[1])
        if (
            year_text is None
            or mon_text is None
            or len(parts[0]) != 4
            or len(parts[1]) != 2
            or parts[0] != parts[0].strip()
            or parts[1] != parts[1].strip()
        ):
            return None, None
        year, mon = int(year_text), int(mon_text)
        if year < 1 or not 1 <= mon <= 12:
            return None, None
        try:
            start = date(year, mon, 1)
            end = date(year + (mon == 12), mon % 12 + 1, 1) - timedelta(days=1)
        except ValueError:
            return None, None
        return start.isoformat(), end.isoformat()

    def _owner_payload(
        self,
        conn: Connection,
        month: str,
        site_param: str,
        names_choice: str = "no",
    ) -> Payload:
        start, end = self._owner_bounds(month)
        if start is None or end is None:
            # Pages refuse a bad month before building a payload.
            raise ValueError("month must be YYYY-MM")
        payload = self._period_payload(conn, start, end)
        # Canonical site spelling: "02" (or Arabic-Indic digits)
        # is accepted as site 2 everywhere, so the combined line
        # and the companies total use the same site.
        canonical = formlib.canonical_whole_number(site_param)
        owner_site_id: int | None = None
        if site_param not in ("all", "") and canonical is not None:
            owner_site_id = int(canonical)
            payload["sites"] = [
                s for s in payload["sites"] if s["site_id"] == owner_site_id
            ]
            payload["combined"] = sum_figures([s["figures"] for s in payload["sites"]])
            payload["trir_count"], payload["trir_label"] = self._figures_trir(
                conn, payload["combined"]
            )
        scope_name = "ALL"
        if payload["sites"] and site_param not in ("all", ""):
            scope_name = payload["sites"][0]["name"]
        site_ids = [s["site_id"] for s in payload["sites"]]
        marks = ",".join("?" * len(site_ids)) or "NULL"
        inspections = [
            dict(r)
            for r in conn.execute(
                "SELECT i.id,i.inspection_date,i.area,i.status,s.name site "
                "FROM inspections i JOIN sites s ON s.id=i.site_id WHERE "
                f"i.site_id IN ({marks}) AND i.inspection_date>=? AND "
                "i.inspection_date<=? AND i.withdrawn=0 AND "
                "i.review_status NOT IN ('superseded','withdrawn') AND "
                "i.version=(SELECT MAX(v.version) FROM inspections v WHERE "
                "v.round_id=i.round_id AND v.withdrawn=0) ORDER BY i.id",
                (*site_ids, start, end),
            )
        ]
        # Inspection completion with printed denominator
        # (docs/owner-monthly-report.md 4.2): rounds done / planned
        # rounds in period, plus planned-occurrence completion whose
        # denominator excludes cancelled-with-reason. Both are frozen
        # into the payload, so an issued version never gains or moves
        # a figure when re-rendered later.
        done = sum(1 for i in inspections if i["status"] == "done")
        still_planned = sum(1 for i in inspections if i["status"] == "planned")
        denominator = done + still_planned
        if denominator:
            pct = (Decimal(done * 100) / denominator).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            completion_text = f"{pct:.2f}% ({done}/{denominator})"
        else:
            completion_text = "not computed (denominator 0)"
        inspection_completion = {
            "done": done,
            "still_planned": still_planned,
            "denominator": denominator,
            "text": completion_text,
        }
        plan_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT o.id,o.status,o.completed_date,o.due_date,"
                "o.trigger,o.shift,o.cancel_reason,i.site_id,i.area,"
                "i.title,i.owner,s.name site "
                "FROM plan_occurrences o JOIN plan_items i "
                "ON i.id=o.item_id JOIN sites s ON s.id=i.site_id WHERE "
                f"i.site_id IN ({marks}) AND o.due_date>=? AND "
                "o.due_date<=? ORDER BY o.due_date,o.id",
                (*site_ids, start, end),
            )
        ]
        inspection_plan = plan_summary(plan_rows, end)

        # Per-site / per-owner breakdown + named missed/late/cancelled
        # lists (docs/owner-monthly-report.md 4.2). Owner is the name
        # recorded on the plan item (person or company as entered);
        # no company mapping is invented. Every group reuses
        # rules.plan_summary, so groups reconcile to the total above
        # and cancelled-with-reason stays out of each denominator.
        # Frozen into the payload: an issued version without this key
        # renders exactly as issued, with no breakdown gained.
        def _named(rows: list[dict[Any, Any]]) -> list[dict[str, Any]]:
            return [
                {
                    "site": r["site"],
                    "area": r["area"],
                    "title": r["title"],
                    "due_date": r["due_date"],
                    "shift": r["shift"],
                    "owner": r["owner"],
                    "completed_date": r["completed_date"],
                    "cancel_reason": r["cancel_reason"],
                }
                for r in rows
            ]

        inspection_breakdown = {
            "by_site": [
                dict(
                    {"site": s["name"]},
                    **plan_summary(
                        [r for r in plan_rows if r["site_id"] == s["site_id"]], end
                    ),
                )
                for s in payload["sites"]
            ],
            "by_owner": [
                dict(
                    {"owner": owner},
                    **plan_summary([r for r in plan_rows if r["owner"] == owner], end),
                )
                for owner in sorted({r["owner"] for r in plan_rows})
            ],
            "missed": _named([r for r in plan_rows if r["status"] == "missed"]),
            "late": _named(
                [
                    r
                    for r in plan_rows
                    if r["status"] == "completed"
                    and r["completed_date"] > r["due_date"]
                ]
            ),
            "cancelled": _named([r for r in plan_rows if r["status"] == "cancelled"]),
        }
        actions = [
            dict(r)
            for r in conn.execute(
                "SELECT a.id,a.title,a.owner,a.due_date,a.status,"
                "a.created_date,a.closed_date,s.name site FROM actions a "
                f"JOIN sites s ON s.id=a.site_id WHERE a.site_id IN ({marks}) "
                "AND a.status!='withdrawn' ORDER BY a.due_date,a.id",
                site_ids,
            )
        ]
        if names_choice != "yes":
            for a in actions:
                a["owner"] = ""
        open_start = sum(
            1
            for a in actions
            if a["created_date"] < start
            and (not a["closed_date"] or a["closed_date"] >= start)
        )
        opened = sum(1 for a in actions if start <= a["created_date"] <= end)
        closed = sum(1 for a in actions if start <= (a["closed_date"] or "") <= end)
        open_end = sum(
            1
            for a in actions
            if a["created_date"] <= end
            and (not a["closed_date"] or a["closed_date"] > end)
        )
        overdue = [
            a
            for a in actions
            if a["created_date"] <= end
            and (not a["closed_date"] or a["closed_date"] > end)
            and a["due_date"] < end
        ]
        undecided = [
            r["case_number"] or f"#{r['id']}"
            for r in conn.execute(
                "SELECT id,case_number FROM incidents WHERE "
                f"site_id IN ({marks}) AND incident_date>=? AND "
                "incident_date<=? AND withdrawn=0 AND decided=0",
                (*site_ids, start, end),
            )
        ]
        warnings: list[str] = []
        if undecided:
            warnings.append("Undecided cases in period: " + ", ".join(undecided))
        for s in payload["sites"]:
            if Decimal(str(s["figures"]["hours"])) <= 0 and s["figures"]["total_cases"]:
                warnings.append(
                    f"{s['name']}: cases but no hours recorded — "
                    "rate not computed, no guessed denominator."
                )
        if overdue:
            warnings.append(
                f"{len(overdue)} corrective action(s) "
                "overdue at period end, listed below."
            )
        for s in payload["sites"]:
            entries = s.get("partial_hours") or s.get("cross_month_hours", [])
            seen = {c["id"] for c in entries}
            entries = entries + [
                c for c in s.get("cross_month_hours", []) if c["id"] not in seen
            ]
            for c in entries:
                if not (
                    Decimal(c["unallocated"]) or c in s.get("cross_month_hours", [])
                ):
                    continue
                outside = c.get(
                    "outside",
                    str(
                        Decimal(c["hours"])
                        - Decimal(c["allocated"])
                        - Decimal(c["unallocated"])
                    ),
                )
                total, allocated, unallocated, remainder = self._printed_hours(
                    Decimal(c["hours"]),
                    Decimal(c["allocated"]),
                    Decimal(c["unallocated"]),
                    Decimal(outside),
                )
                warnings.append(
                    f"{s['name']}: partial/cross-month hours period "
                    f"{c['period_start']} to {c['period_end']} "
                    f"({total} hours = {allocated} allocated "
                    f"to this month + {unallocated} unallocated "
                    f"+ {remainder} outside this period); allocation: "
                    f"{s['hours_allocation_label']}."
                )
        companies_data = self._company_figures(
            conn, start, end, owner_site_id, include_names=False
        )
        payload.update(
            {
                "kind": "owner",
                "month": month,
                "identity": f"OR-{month}-{scope_name}",
                "scope": str(owner_site_id) if owner_site_id else str(site_param),
                "scope_name": scope_name,
                "inspections": inspections,
                "inspection_completion": inspection_completion,
                "inspection_plan": inspection_plan,
                "inspection_breakdown": inspection_breakdown,
                "actions": {
                    "open_start": open_start,
                    "opened": opened,
                    "closed": closed,
                    "open_end": open_end,
                    "overdue": overdue,
                    "all": actions,
                },
                "warnings": warnings,
                "recorded_sections": self._owner_recorded_sections(conn, start, end),
                "recorded_counts": self._owner_recorded_counts(conn, start, end),
                "companies": companies_data,
                "not_recorded": (
                    [] if companies_data["rows"] else ["Subcontractor companies"]
                ),
                "names_choice": names_choice,
            }
        )
        return payload

    def _owner_recorded_counts(
        self, conn: Connection, start: str, end: str
    ) -> dict[str, int]:
        """All-sites training/permit counts for the owner CSV."""
        training = conn.execute(
            "SELECT COUNT(*) FROM training_records WHERE withdrawn=0 "
            "AND training_date>=? AND training_date<=?",
            (start, end),
        ).fetchone()[0]
        permits = conn.execute(
            "SELECT COUNT(*) FROM permits WHERE substr(starts_at,1,10)"
            ">=? AND substr(starts_at,1,10)<=?",
            (start, end),
        ).fetchone()[0]
        return {"training": training, "permits": permits}

    def _owner_recorded_sections(
        self, conn: Connection, start: str, end: str
    ) -> list[tuple[str, str]]:
        training = conn.execute(
            "SELECT COUNT(*) FROM training_records WHERE withdrawn=0 "
            "AND training_date>=? AND training_date<=?",
            (start, end),
        ).fetchone()[0]
        permits = conn.execute(
            "SELECT COUNT(*) FROM permits WHERE substr(starts_at,1,10)"
            ">=? AND substr(starts_at,1,10)<=?",
            (start, end),
        ).fetchone()[0]
        # These counts are all-sites (training/permits carry no
        # site scope here), labelled so in a site report too.
        return [
            (
                "Training and certificates (all sites)",
                f"Training records recorded: {training} in this period."
                if training
                else "Not recorded in Siteward for this period — no figure "
                "is invented for this section.",
            ),
            (
                "Hazardous-work permits (all sites)",
                f"Permits recorded: {permits} starting in this period."
                if permits
                else "Not recorded in Siteward for this period — no figure "
                "is invented for this section.",
            ),
        ]
