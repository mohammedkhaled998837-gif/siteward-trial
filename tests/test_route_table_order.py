"""The route table, in order, byte for byte.

Board page/CSV pairs are emitted by one function; the table
must stay exactly the 460 entries, in the order, that the
hand-written table had, because the first matching pattern
wins. The hash is over one ``pattern|handler|params`` line per
route, in table order.
"""

import hashlib
import unittest

from siteward.web_routes_core import core_routes
from siteward.web_routes_records import records_routes
from siteward.web_routes_safety import safety_routes
from siteward.web_routes_work import work_routes


class _App:
    def __getattr__(self, name):
        def handler(*args, **kwargs):
            return None

        handler.__name__ = name
        return handler


class RouteTableOrderTest(unittest.TestCase):
    def test_route_list_and_order_unchanged(self):
        app = _App()
        routes = (
            core_routes(app)
            + records_routes(app)
            + work_routes(app)
            + safety_routes(app)
        )
        lines = [f"{p}|{h.__name__}|{s!r}" for p, h, s in routes]
        self.assertEqual(len(routes), 460)
        self.assertEqual(
            hashlib.sha256("\n".join(lines).encode()).hexdigest(),
            "0edd2699fc15f676a4f1468734bfc32ac5329b4686796c49289f7cf40861bc63",
        )
        self.assertEqual(lines[0].split("|")[1], "dashboard")
        self.assertEqual(lines[-1].split("|")[1], "chemical_correct")
