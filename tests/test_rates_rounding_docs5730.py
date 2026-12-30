"""docs/rates.md must disclose how the printed DART parts round.

Hand calculation first: at 30,000 hours with one days-away case
(column H) and one restricted-only case (column I), each part is
exactly 1 x 200,000 / 30,000 = 6.666..., and DART is exactly
2 x 200,000 / 30,000 = 13.333..., printed 13.33. Rounding each
part alone would print 6.67 + 6.67 = 13.34, which is not the
printed DART rate, so the parts are rounded in cents by largest
remainder (tie to DAFW, the first printed line) and the report
prints 6.67 + 6.66 = 13.33. The rates page must say so, with the
example, or a reader checking the printed parts against the
printed total finds a contradiction the page never explains.
"""

import pathlib
import unittest
from decimal import Decimal

ROOT = pathlib.Path(__file__).resolve().parents[1]


class RatesRoundingDocsTests(unittest.TestCase):
    def test_rates_page_discloses_part_rounding_with_example(self):
        rates = " ".join((ROOT / "docs" / "rates.md").read_text("utf-8").split())
        self.assertIn("DAFW plus restricted is the DART rate", rates)
        self.assertIn(
            "the two parts are rounded in cents by largest remainder",
            rates,
        )
        self.assertIn("so the printed parts sum to the printed DART rate", rates)
        self.assertIn("a part can differ by 0.01 from rounding it alone", rates)
        self.assertIn("DAFW 6.67 + restricted 6.66 = DART 13.33", rates)
        self.assertEqual(Decimal("6.67") + Decimal("6.66"), Decimal("13.33"))


if __name__ == "__main__":
    unittest.main()
