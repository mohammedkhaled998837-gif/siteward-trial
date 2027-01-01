"""Route table segment: work.

Work controls and people: JHA, toolbox, committee, drills,
safety walks, orientation, corrections, exposure, visitors
and induction, lone workers, PPE, confined spaces, LOTO.

Entries keep their original order across the segments in
web_routing.AppRoutingMixin.route; the first matching pattern
wins, exactly as in the single table this was split from.
"""

from collections.abc import Callable
from typing import Any

from .pages.common import Response
from .web_address import (
    _CORRECTIONS_PARAMS,
    _LONE_PARAMS,
    _PERMITS_PARAMS,
    AddressParams,
)
from .web_params_boards_ad import (
    _ATTENDANT_BOARD_PARAMS,
    _CHAIR_BOARD_PARAMS,
    _COMMITTEE_BOARD_PARAMS,
    _COMMITTEE_DECISIONS_BOARD_PARAMS,
    _CORRECTIONS_BOARD_PARAMS,
    _DRILL_BOARD_PARAMS,
)
from .web_params_boards_eh import (
    _ENTRY_SUPERVISOR_BOARD_PARAMS,
    _EXIT_RECORDER_BOARD_PARAMS,
    _EXPOSURE_BOARD_PARAMS,
    _EXPOSURE_HISTORY_BOARD_PARAMS,
)
from .web_params_boards_il import (
    _INDUCTION_BOARD_PARAMS,
    _INDUCTOR_BOARD_PARAMS,
    _JHA_BOARD_PARAMS,
    _JHA_HISTORY_BOARD_PARAMS,
    _LOCK_OWNER_BOARD_PARAMS,
    _LOCK_RELEASER_BOARD_PARAMS,
    _LONE_BOARD_PARAMS,
    _LOTO_BOARD_PARAMS,
)
from .web_params_boards_mp import (
    _ORGANISATION_BOARD_PARAMS,
    _ORIENTATION_BOARD_PARAMS,
    _PPE_BOARD_PARAMS,
    _PPE_ITEM_BOARD_PARAMS,
    _PREPARER_BOARD_PARAMS,
)
from .web_params_boards_qz import (
    _RECEIVER_BOARD_PARAMS,
    _TOOLBOX_BOARD_PARAMS,
    _VISITOR_BOARD_PARAMS,
)
from .web_routes_board import board_routes


def work_routes(
    app: Any,
) -> list[tuple[str, Callable[..., Response], AddressParams | None]]:
    return [
        (r"^/jha$", app.jha_list, None),
        *board_routes(app, "jha-board", _JHA_BOARD_PARAMS),
        *board_routes(app, "jha-history-board", _JHA_HISTORY_BOARD_PARAMS),
        *board_routes(app, "preparer-board", _PREPARER_BOARD_PARAMS),
        (r"^/jha/(\d+)$", app.jha_detail, None),
        (r"^/jha/(\d+)\.csv$", app.jha_csv, None),
        *board_routes(app, "toolbox-board", _TOOLBOX_BOARD_PARAMS),
        (r"^/toolbox$", app.toolbox, None),
        (r"^/toolbox/(\d+)\.csv$", app.toolbox_csv, None),
        (r"^/toolbox/(\d+)$", app.toolbox_detail, None),
        (r"^/toolbox/(\d+)/correct$", app.toolbox_correct, None),
        (r"^/toolbox/(\d+)/(withdraw|restore)$", app.toolbox_withdraw, None),
        (r"^/committee$", app.committee, None),
        (r"^/committee\.csv$", app.committee_csv, None),
        (r"^/committee/(\d+)$", app.committee_detail, None),
        (r"^/committee/(\d+)\.csv$", app.committee_one_csv, None),
        *board_routes(app, "committee-board", _COMMITTEE_BOARD_PARAMS),
        *board_routes(
            app, "committee-decisions-board", _COMMITTEE_DECISIONS_BOARD_PARAMS
        ),
        *board_routes(app, "chair-board", _CHAIR_BOARD_PARAMS),
        *board_routes(app, "drill-board", _DRILL_BOARD_PARAMS),
        (r"^/drills$", app.drills, None),
        (r"^/drills\.csv$", app.drills_csv, None),
        (r"^/drills/(\d+)$", app.drill_detail, None),
        (r"^/drills/(\d+)\.csv$", app.drill_one_csv, None),
        (r"^/safety-walk$", app.safety_walk, None),
        (r"^/safety-walk\.csv$", app.safety_walk_csv, None),
        (r"^/safety-walk/(\d+)$", app.safety_walk_detail, None),
        (
            r"^/safety-walk/(\d+)/finding/(\d+)$",
            app.safety_finding_action,
            None,
        ),
        (r"^/emergency-card$", app.emergency_card, None),
        (r"^/emergency-card\.csv$", app.emergency_card_csv, None),
        (r"^/emergency-card/(\d+)$", app.emergency_card_detail, None),
        (
            r"^/emergency-card/(\d+)/contact/(\d+)$",
            app.emergency_contact_action,
            None,
        ),
        (r"^/drills/(\d+)/muster\.csv$", app.drill_muster_csv, None),
        (
            r"^/subcontractor-orientation$",
            app.sub_orientation,
            None,
        ),
        (
            r"^/subcontractor-orientation\.csv$",
            app.sub_orientation_csv,
            None,
        ),
        (
            r"^/subcontractor-orientation/(\d+)$",
            app.sub_orientation_detail,
            None,
        ),
        (
            r"^/subcontractor-orientation/(\d+)/attendee/(\d+)$",
            app.sub_orientation_attendee_action,
            None,
        ),
        *board_routes(app, "orientation-board", _ORIENTATION_BOARD_PARAMS),
        (r"^/corrections$", app.corrections, _CORRECTIONS_PARAMS),
        *board_routes(app, "corrections-board", _CORRECTIONS_BOARD_PARAMS),
        (r"^/exposure$", app.exposure, None),
        (r"^/exposure/import$", app.exposure_import, None),
        (r"^/exposure\.csv$", app.exposure_csv, None),
        (r"^/exposure/(\d+)$", app.exposure_detail, None),
        *board_routes(app, "exposure-board", _EXPOSURE_BOARD_PARAMS),
        *board_routes(app, "exposure-history-board", _EXPOSURE_HISTORY_BOARD_PARAMS),
        (r"^/visitor-inductions$", app.visitor_inductions, None),
        (
            r"^/visitor-inductions\.csv$",
            app.visitor_inductions_csv,
            None,
        ),
        (
            r"^/visitor-inductions/(\d+)$",
            app.visitor_induction_detail,
            None,
        ),
        *board_routes(app, "induction-board", _INDUCTION_BOARD_PARAMS),
        *board_routes(app, "inductor-board", _INDUCTOR_BOARD_PARAMS),
        *board_routes(app, "organisation-board", _ORGANISATION_BOARD_PARAMS),
        (r"^/visitors$", app.visitors, None),
        (r"^/visitors\.csv$", app.visitors_csv, None),
        (r"^/visitors/(\d+)$", app.visitor_detail, None),
        *board_routes(app, "visitor-board", _VISITOR_BOARD_PARAMS),
        *board_routes(app, "lone-board", _LONE_BOARD_PARAMS),
        *board_routes(app, "receiver-board", _RECEIVER_BOARD_PARAMS),
        (r"^/lone-workers$", app.lone_workers, _LONE_PARAMS),
        (r"^/lone-workers\.csv$", app.lone_workers_csv, _LONE_PARAMS),
        (r"^/lone-workers/(\d+)$", app.lone_worker_detail, _LONE_PARAMS),
        (
            r"^/lone-workers/(\d+)/check-in$",
            app.lone_worker_checkin,
            None,
        ),
        (r"^/lone-workers/(\d+)/close$", app.lone_worker_close, None),
        (
            r"^/lone-workers/(\d+)/correct-contact$",
            app.lone_worker_correct_contact,
            None,
        ),
        (
            r"^/lone-workers/(\d+)/(withdraw|restore)$",
            app.lone_worker_withdraw,
            None,
        ),
        *board_routes(app, "ppe-board", _PPE_BOARD_PARAMS),
        *board_routes(app, "ppe-item-board", _PPE_ITEM_BOARD_PARAMS),
        (r"^/ppe$", app.ppe, None),
        (r"^/ppe\.csv$", app.ppe_csv, None),
        (r"^/ppe/(\d+)$", app.ppe_detail, None),
        *board_routes(app, "confined-board", _PERMITS_PARAMS),
        (r"^/attendant-board$", app.attendant_board, _ATTENDANT_BOARD_PARAMS),
        *board_routes(app, "exit-recorder-board", _EXIT_RECORDER_BOARD_PARAMS),
        (
            r"^/attendant-board\.csv$",
            app.attendant_board_csv,
            _ATTENDANT_BOARD_PARAMS,
        ),
        *board_routes(app, "entry-supervisor-board", _ENTRY_SUPERVISOR_BOARD_PARAMS),
        (r"^/confined-entries$", app.confined_entries, None),
        (r"^/confined-entries\.csv$", app.confined_csv, None),
        (r"^/confined-entries/(\d+)$", app.confined_detail, None),
        (r"^/loto$", app.loto, None),
        *board_routes(app, "loto-board", _LOTO_BOARD_PARAMS),
        *board_routes(app, "lock-owner-board", _LOCK_OWNER_BOARD_PARAMS),
        *board_routes(app, "lock-releaser-board", _LOCK_RELEASER_BOARD_PARAMS),
        (r"^/loto\.csv$", app.loto_csv, None),
        (r"^/loto/(\d+)$", app.loto_detail, None),
    ]
