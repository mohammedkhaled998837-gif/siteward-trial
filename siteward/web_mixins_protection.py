"""Page-mixin registry: protection.

Worker protection: exposure, visitors and induction,
lone workers, PPE, confined spaces, LOTO, first aid,
checker boards, hazard board.

The order of the mixins is the method-resolution order
SitewardApp has always had: where two mixins define the same
helper, the earlier one wins. Do not reorder.
"""

from .pages.attendant_board import AttendantBoardMixin
from .pages.confined import ConfinedMixin
from .pages.electrical_inspector_board import (
    ElectricalInspectorBoardMixin,
)
from .pages.entry_supervisor_board import EntrySupervisorBoardMixin
from .pages.exit_recorder_board import ExitRecorderBoardMixin
from .pages.exposure import ExposureMixin
from .pages.exposure_board import ExposureBoardMixin
from .pages.exposure_history_board import ExposureHistoryBoardMixin
from .pages.fall_checker_board import FallCheckerBoardMixin
from .pages.first_aid import FirstAidMixin
from .pages.first_aid_board import FirstAidBoardMixin
from .pages.hazard_board import HazardBoardMixin
from .pages.induction_board import InductionBoardMixin
from .pages.inductor_board import InductorBoardMixin
from .pages.kit_checker_board import KitCheckerBoardMixin
from .pages.lock_owner_board import LockOwnerBoardMixin
from .pages.lock_releaser_board import LockReleaserBoardMixin
from .pages.lone_board import LoneBoardMixin
from .pages.lone_workers import LoneWorkersMixin
from .pages.loto import LotoMixin
from .pages.loto_board import LotoBoardMixin
from .pages.organisation_board import OrganisationBoardMixin
from .pages.ppe import PpeMixin
from .pages.ppe_board import PpeBoardMixin
from .pages.ppe_item_board import PpeItemBoardMixin
from .pages.receiver_board import ReceiverBoardMixin
from .pages.visitor_board import VisitorBoardMixin
from .pages.visitor_induction import VisitorInductionMixin
from .pages.visitors import VisitorsMixin


class ProtectionPageMixins(
    ExposureMixin,
    ExposureBoardMixin,
    ExposureHistoryBoardMixin,
    VisitorInductionMixin,
    InductionBoardMixin,
    InductorBoardMixin,
    OrganisationBoardMixin,
    VisitorsMixin,
    VisitorBoardMixin,
    LoneWorkersMixin,
    LoneBoardMixin,
    ReceiverBoardMixin,
    PpeMixin,
    PpeBoardMixin,
    PpeItemBoardMixin,
    ConfinedMixin,
    AttendantBoardMixin,
    ExitRecorderBoardMixin,
    EntrySupervisorBoardMixin,
    LotoMixin,
    LotoBoardMixin,
    LockOwnerBoardMixin,
    LockReleaserBoardMixin,
    FirstAidMixin,
    FirstAidBoardMixin,
    KitCheckerBoardMixin,
    FallCheckerBoardMixin,
    ElectricalInspectorBoardMixin,
    HazardBoardMixin,
):
    """Worker-protection page mixins, combined."""
