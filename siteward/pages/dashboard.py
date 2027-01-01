"""Today dashboard page."""

from .common import Connection, Fields, Files, PageMixin, Response, esc
from .dashboard_part1 import DashboardPart1Mixin
from .dashboard_part2 import DashboardPart2Mixin
from .dashboard_part3 import DashboardPart3Mixin
from .dashboard_part4 import DashboardPart4Mixin
from .dashboard_part5 import DashboardPart5Mixin
from .dashboard_part6 import DashboardPart6Mixin


class DashboardMixin(
    DashboardPart1Mixin,
    DashboardPart2Mixin,
    DashboardPart3Mixin,
    DashboardPart4Mixin,
    DashboardPart5Mixin,
    DashboardPart6Mixin,
    PageMixin,
):
    @staticmethod
    def _case_name(privacy: object, name: object) -> str:
        # A privacy-concern case is "Privacy Case" on Today too,
        # as on the log; the real name stays on the privacy list.
        return "Privacy Case" if privacy else esc(str(name or ""))

    # -- dashboard --------------------------------------------------------

    # -- dashboard --------------------------------------------------------
    def dashboard(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        body, today, undecided, late, planned = self._dashboard_part1(conn)
        body = self._dashboard_part2(conn, today, body)
        body = self._dashboard_part3(conn, today, body)
        body = self._dashboard_part4(conn, today, body)
        body = self._dashboard_part5(conn, today, body)
        body = self._dashboard_part6(conn, today, body, undecided, late, planned)
        return self.html("Today", body)
