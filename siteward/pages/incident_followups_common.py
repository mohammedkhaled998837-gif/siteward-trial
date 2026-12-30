"""Shared incident follow-up label; privacy cases never named."""

from .common import Row


def incident_label(r: Row) -> str:
    if r["privacy_case"]:
        who = "Privacy Case"
    else:
        who = r["case_number"] or f"incident {r['incident_id']}"
    return f"{who} · {r['incident_date']} · {r['site_name']}"
