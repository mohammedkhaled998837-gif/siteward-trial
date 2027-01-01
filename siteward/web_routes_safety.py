"""Route table segment: safety.

Safety operations: first aid, GFCI, training boards, lifts,
fire watch, excavations, heat, fall and electrical boards,
scaffolds, training matrix, weather stops, follow-ups,
gate and muster boards, chemicals.

Entries keep their original order across the segments in
web_routing.AppRoutingMixin.route; the first matching pattern
wins, exactly as in the single table this was split from.
"""

from collections.abc import Callable
from typing import Any

from .pages.common import Response
from .web_address import (
    _GATE_PARAMS,
    _MUSTER_PARAMS,
    AddressParams,
)
from .web_params_boards_ad import (
    _CASE_BOARD_PARAMS,
    _CERTIFIER_BOARD_PARAMS,
    _CRANE_BOARD_PARAMS,
    _DECIDER_BOARD_PARAMS,
)
from .web_params_boards_eh import (
    _ELECTRICAL_INSPECTOR_BOARD_PARAMS,
    _EXCAVATION_COMPETENT_BOARD_PARAMS,
    _FALL_CHECKER_BOARD_PARAMS,
    _FINDING_CLOSER_BOARD_PARAMS,
    _FIRE_WATCH_BOARD_PARAMS,
    _FIRE_WATCH_CHECKER_BOARD_PARAMS,
    _FIRST_AID_BOARD_PARAMS,
    _FOLLOWUP_BOARD_PARAMS,
    _FOLLOWUP_DOER_BOARD_PARAMS,
    _GFCI_BOARD_PARAMS,
    _HEAT_BOARD_PARAMS,
    _HEAT_PLAN_BOARD_PARAMS,
    _HEAT_PLAN_CHECKER_BOARD_PARAMS,
)
from .web_params_boards_il import (
    _KIT_CHECKER_BOARD_PARAMS,
    _LIFT_BOARD_PARAMS,
    _LIFT_DIRECTOR_BOARD_PARAMS,
)
from .web_params_boards_mp import (
    _MATRIX_BOARD_PARAMS,
    _MEASURER_BOARD_PARAMS,
    _OPERATOR_BOARD_PARAMS,
    _PRIORITY_BOARD_PARAMS,
)
from .web_params_boards_qz import (
    _SCAFFOLD_BOARD_PARAMS,
    _SCAFFOLD_COMPETENT_BOARD_PARAMS,
    _TESTER_BOARD_PARAMS,
    _TRAINER_BOARD_PARAMS,
    _TRAINING_BOARD_PARAMS,
    _WALK_BOARD_PARAMS,
    _WATCHER_BOARD_PARAMS,
    _WEATHER_BOARD_PARAMS,
    _YEAR_BOARD_PARAMS,
)
from .web_routes_board import board_routes


def safety_routes(
    app: Any,
) -> list[tuple[str, Callable[..., Response], AddressParams | None]]:
    return [
        (r"^/first-aid$", app.first_aid, None),
        *board_routes(app, "first-aid-board", _FIRST_AID_BOARD_PARAMS),
        (r"^/first-aid\.csv$", app.first_aid_csv, None),
        (r"^/first-aid/(\d+)$", app.first_aid_detail, None),
        *board_routes(app, "gfci-board", _GFCI_BOARD_PARAMS),
        *board_routes(app, "kit-checker-board", _KIT_CHECKER_BOARD_PARAMS),
        *board_routes(app, "tester-board", _TESTER_BOARD_PARAMS),
        *board_routes(app, "training-board", _TRAINING_BOARD_PARAMS),
        *board_routes(app, "trainer-board", _TRAINER_BOARD_PARAMS),
        *board_routes(app, "case-board", _CASE_BOARD_PARAMS),
        *board_routes(app, "treatment-facility-board", _CASE_BOARD_PARAMS),
        *board_routes(app, "scenario-board", _CASE_BOARD_PARAMS),
        (r"^/gfci$", app.gfci, None),
        (r"^/gfci\.csv$", app.gfci_csv, None),
        (r"^/gfci/(\d+)$", app.gfci_detail, None),
        *board_routes(app, "lift-board", _LIFT_BOARD_PARAMS),
        *board_routes(app, "operator-board", _OPERATOR_BOARD_PARAMS),
        *board_routes(app, "lift-director-board", _LIFT_DIRECTOR_BOARD_PARAMS),
        *board_routes(app, "crane-board", _CRANE_BOARD_PARAMS),
        (r"^/lifts$", app.lifts, None),
        (r"^/lifts\.csv$", app.lifts_csv, None),
        (r"^/lifts-checklist\.csv$", app.lifts_checklist_csv, None),
        (r"^/lifts/(\d+)$", app.lift_detail, None),
        (r"^/fire-watch$", app.fire_watch, None),
        *board_routes(app, "fire-watch-board", _FIRE_WATCH_BOARD_PARAMS),
        *board_routes(
            app, "fire-watch-checker-board", _FIRE_WATCH_CHECKER_BOARD_PARAMS
        ),
        *board_routes(app, "watcher-board", _WATCHER_BOARD_PARAMS),
        (r"^/fire-watch\.csv$", app.fire_watch_csv, None),
        (r"^/fire-watch/(\d+)/checks\.csv$", app.fire_watch_checks_csv, None),
        (r"^/fire-watch/(\d+)$", app.fire_watch_detail, None),
        (r"^/excavations$", app.excavations, None),
        (r"^/excavations\.csv$", app.excavations_csv, None),
        (r"^/excavations/(\d+)$", app.excavation_detail, None),
        *board_routes(app, "excavation-board", None),
        *board_routes(
            app, "excavation-competent-board", _EXCAVATION_COMPETENT_BOARD_PARAMS
        ),
        (
            r"^/excavation-board/(\d+)/inspect$",
            app.excavation_board_inspect,
            None,
        ),
        (
            r"^/excavation-inspections\.csv$",
            app.excavation_inspections_csv,
            None,
        ),
        (r"^/heat$", app.heat, None),
        *board_routes(app, "heat-board", _HEAT_BOARD_PARAMS),
        *board_routes(app, "measurer-board", _MEASURER_BOARD_PARAMS),
        (r"^/heat\.csv$", app.heat_csv, None),
        (r"^/heat/(\d+)$", app.heat_detail, None),
        (r"^/fall-board$", app.fall_board, None),
        *board_routes(app, "fall-checker-board", _FALL_CHECKER_BOARD_PARAMS),
        *board_routes(
            app, "electrical-inspector-board", _ELECTRICAL_INSPECTOR_BOARD_PARAMS
        ),
        (r"^/fall-board\.csv$", app.fall_board_csv, None),
        (r"^/fall-board/(\d+)$", app.fall_board_detail, None),
        (
            r"^/fall-board/(\d+)/check$",
            app.fall_board_check,
            None,
        ),
        (r"^/heat-plan$", app.heat_plan, None),
        *board_routes(app, "heat-plan-board", _HEAT_PLAN_BOARD_PARAMS),
        *board_routes(app, "heat-plan-checker-board", _HEAT_PLAN_CHECKER_BOARD_PARAMS),
        (r"^/heat-plan\.csv$", app.heat_plan_csv, None),
        (r"^/heat-plan/(\d+)$", app.heat_plan_detail, None),
        *board_routes(app, "electrical-board", None),
        (
            r"^/electrical-board/(\d+)$",
            app.electrical_board_detail,
            None,
        ),
        *board_routes(app, "tool-board", None),
        (r"^/tool-board/(\d+)$", app.tool_board_detail, None),
        (r"^/scaffolds$", app.scaffolds, None),
        (r"^/scaffolds\.csv$", app.scaffolds_csv, None),
        (r"^/scaffolds/(\d+)$", app.scaffold_detail, None),
        (r"^/scaffold-tags$", app.scaffold_tags, None),
        (r"^/scaffold-tags\.csv$", app.scaffold_tags_csv, None),
        *board_routes(app, "scaffold-board", _SCAFFOLD_BOARD_PARAMS),
        *board_routes(
            app, "scaffold-competent-board", _SCAFFOLD_COMPETENT_BOARD_PARAMS
        ),
        (r"^/scaffolds/(\d+)/tag$", app.scaffold_tag_card, None),
        *board_routes(app, "matrix-board", _MATRIX_BOARD_PARAMS),
        (r"^/training-matrix$", app.training_matrix, None),
        (r"^/training-matrix\.csv$", app.training_matrix_csv, None),
        (
            r"^/training-matrix/(\d+)/(correct|withdraw|restore)$",
            app.training_matrix_action,
            None,
        ),
        (r"^/weather-stops$", app.weather_stops, None),
        *board_routes(app, "weather-board", _WEATHER_BOARD_PARAMS),
        *board_routes(app, "decider-board", _DECIDER_BOARD_PARAMS),
        (r"^/weather-stops\.csv$", app.weather_stops_csv, None),
        (r"^/weather-stops/(\d+)$", app.weather_stop_detail, None),
        *board_routes(app, "followup-board", _FOLLOWUP_BOARD_PARAMS),
        *board_routes(app, "followup-doer-board", _FOLLOWUP_DOER_BOARD_PARAMS),
        *board_routes(app, "year-board", _YEAR_BOARD_PARAMS),
        *board_routes(app, "certifier-board", _CERTIFIER_BOARD_PARAMS),
        (r"^/incident-followups$", app.incident_followups, None),
        (r"^/incident-followups\.csv$", app.incident_followups_csv, None),
        (r"^/incident-followups/(\d+)$", app.incident_followup_detail, None),
        *board_routes(app, "gate-board", _GATE_PARAMS),
        *board_routes(app, "muster-board", _MUSTER_PARAMS),
        *board_routes(app, "walk-board", _WALK_BOARD_PARAMS),
        *board_routes(app, "walker-board", _WALK_BOARD_PARAMS),
        *board_routes(app, "priority-board", _PRIORITY_BOARD_PARAMS),
        *board_routes(app, "finding-closer-board", _FINDING_CLOSER_BOARD_PARAMS),
        *board_routes(app, "chemical-board", None),
        *board_routes(app, "sds-board", None),
        *board_routes(app, "label-board", None),
        (r"^/chemicals$", app.chemicals, None),
        (r"^/chemicals/import$", app.chemicals_import, None),
        (r"^/chemicals\.csv$", app.chemicals_csv, None),
        (r"^/chemicals/(\d+)/sds$", app.chemical_sds, None),
        (r"^/chemicals/(\d+)/(remove|restore)$", app.chemical_remove, None),
        (r"^/chemicals/(\d+)/correct$", app.chemical_correct, None),
    ]
