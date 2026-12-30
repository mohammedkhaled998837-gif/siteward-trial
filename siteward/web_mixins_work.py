"""Page-mixin registry: work.

Work controls: training and permits, equipment, JHA,
toolbox, ladders, chemicals, committee, drills,
orientation, safety walks, priority board.

The order of the mixins is the method-resolution order
SitewardApp has always had: where two mixins define the same
helper, the earlier one wins. Do not reorder.
"""

from collections.abc import Iterable

from .pages.chemical_board import ChemicalBoardMixin
from .pages.chemicals import ChemicalsMixin
from .pages.committee import CommitteeMixin
from .pages.committee_board import CommitteeBoardMixin
from .pages.committee_decisions_board import CommitteeDecisionsBoardMixin
from .pages.drill_board import DrillBoardMixin
from .pages.drills import DrillsMixin
from .pages.emergency_card import EmergencyCardMixin
from .pages.equipment import EquipmentMixin
from .pages.equipment_board import EquipmentBoardMixin
from .pages.equipment_kind_board import EquipmentKindBoardMixin
from .pages.jha import JhaMixin
from .pages.jha_board import JhaBoardMixin
from .pages.jha_history_board import JhaHistoryBoardMixin
from .pages.label_board import LabelBoardMixin
from .pages.ladder_board import LadderBoardMixin
from .pages.orientation_board import OrientationBoardMixin
from .pages.preparer_board import PreparerBoardMixin
from .pages.priority_board import PriorityBoardMixin
from .pages.safety_walk import SafetyWalkMixin
from .pages.sds_board import SdsBoardMixin
from .pages.sub_orientation import SubOrientationMixin
from .pages.toolbox import ToolboxMixin
from .pages.toolbox_board import ToolboxBoardMixin
from .pages.training_permits import TrainingPermitsMixin
from .pages.walk_board import WalkBoardMixin
from .pages.walker_board import WalkerBoardMixin


class WorkPageMixins(
    TrainingPermitsMixin,
    EquipmentMixin,
    EquipmentBoardMixin,
    EquipmentKindBoardMixin,
    JhaMixin,
    JhaBoardMixin,
    JhaHistoryBoardMixin,
    PreparerBoardMixin,
    ToolboxMixin,
    ToolboxBoardMixin,
    LadderBoardMixin,
    ChemicalsMixin,
    ChemicalBoardMixin,
    SdsBoardMixin,
    LabelBoardMixin,
    CommitteeMixin,
    CommitteeBoardMixin,
    CommitteeDecisionsBoardMixin,
    DrillsMixin,
    DrillBoardMixin,
    EmergencyCardMixin,
    SubOrientationMixin,
    OrientationBoardMixin,
    SafetyWalkMixin,
    WalkBoardMixin,
    WalkerBoardMixin,
    PriorityBoardMixin,
):
    """Work-control page mixins, combined."""

    # Provided by AppHelpersMixin earlier in the SitewardApp
    # MRO (web_mixins_core); declared here with that signature
    # because EquipmentMixin declares a narrower one.
    def errors_block(self, errors: Iterable[object]) -> str:
        raise NotImplementedError
