"""Shared rendering/validation for boards and action screens.

One copy of the pieces several screens render identically: the
JHA reviewer/reviser/signer person table, the excavation daily
inspection form fields, the weather-board as-of form and intro,
and the reason/actor/event-date errors plus note appending the
correct/withdraw/restore actions share.  Callers pass their own
labels and counts; the rendered bytes are unchanged.
"""

from collections.abc import Callable, Sequence
from datetime import date
from typing import Protocol, TypeVar

from .common import Fields, PageMixin, esc


class JhaBoardPerson(Protocol):
    name: str
    latest_jha: str
    latest_site: str
    latest_date: str

    @property
    def share(self) -> str: ...


_Person = TypeVar("_Person", bound=JhaBoardPerson)


def jha_person_board_table(
    header: str,
    people: Sequence[_Person],
    asof: date | None,
    counts: Callable[[_Person], str],
    empty_latest: str,
    oldest_label: str,
    oldest: Callable[[_Person], tuple[str, str]],
    oldest_days: str,
) -> str:
    rows = ""
    for person in people:
        share = "undefined" if asof is None else person.share
        if person.latest_date and asof is not None:
            days = (asof - date.fromisoformat(person.latest_date)).days
            latest = (
                f"{esc(person.latest_jha)} at {esc(person.latest_site)} on "
                f"{esc(person.latest_date)}, {days} days before"
            )
        elif person.latest_date:
            latest = (
                f"{esc(person.latest_jha)} at {esc(person.latest_site)} on "
                f"{esc(person.latest_date)}"
            )
        else:
            latest = empty_latest
        oldest_jha, oldest_date = oldest(person)
        if oldest_date and asof is not None:
            waiting = (asof - date.fromisoformat(oldest_date)).days
            latest += (
                f"; oldest {oldest_label} {esc(oldest_jha)} "
                f"since {esc(oldest_date)}, " + oldest_days.format(waiting)
            )
        rows += (
            f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
            f"<td>{counts(person)}</td>"
            f"<td>{share}</td>"
            f"<td>{latest}</td></tr>"
        )
    return header + rows + "</table>"


def excavation_inspection_fields() -> str:
    return (
        "<label>Inspected date (YYYY-MM-DD)</label>"
        "<input name='inspected_date'>"
        "<label>Competent person</label>"
        "<input name='competent_person'>"
        "<label>Result</label><select name='result'>"
        "<option value=''>— choose —</option>"
        "<option value='safe_to_enter'>safe to enter</option>"
        "<option value='hazard_found'>hazard found</option>"
        "</select>"
        "<label>Findings (name the evidence)</label>"
        "<input name='findings'>"
        "<label>Precautions taken</label>"
        "<input name='precautions'>"
        "<label>Notes</label><input name='notes'>"
        "<button>Record inspection</button></form>"
    )


def weather_board_form(asof_value: str) -> str:
    return (
        "<form method='get' class='card'><h2>Read the board at</h2>"
        "<label>As of (YYYY-MM-DD HH:MM)</label>"
        f"<input name='asof' value='{esc(asof_value)}'>"
        "<button>Read board</button></form>"
    )


def weather_board_intro(title: str, per: str) -> str:
    return (
        f"<h1>{title}</h1>"
        f"<p>Weather stops per {per}, from the "
        "<a href='/weather-stops'>weather stoppage register</a>: "
        "each stop's entered threshold and comparison decide "
        "threshold met, a stop with no resume by the entered "
        "moment is still stopped then, and stopped minutes "
        "count up to that moment, never past it. No federal "
        "paragraph sets one weather threshold for all "
        "construction work, so no threshold is assumed here. "
        "Record, resume, withdraw, or restore a stop on the "
        "weather screens and the board moves.</p>"
    )


class ReasonErrorsMixin(PageMixin):
    """Reason/actor/event-date errors and note appending, shared
    by the correct/withdraw/restore action screens."""

    def _reason_errors(self, f: Fields) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("reason", "actor", "event_date")
            if not f.get(k, "").strip()
        ]
        event_date = f.get("event_date", "").strip()
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
            future = self.future_event_date_error(event_date)
            if future:
                errors.append(future)
        return errors

    @staticmethod
    def _note(old: str, addition: str) -> str:
        return addition if not old else old + " " + addition

    @staticmethod
    def _reason_form(action: str, title: str) -> str:
        return (
            f"<form method='post' action='{esc(action)}' class='card'>"
            f"<h2>{esc(title)}</h2>"
            f"<input type='hidden' name='form' value='{esc(title.split()[0].lower())}'>"
            "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
            f"<button>{esc(title)}</button></form>"
        )
