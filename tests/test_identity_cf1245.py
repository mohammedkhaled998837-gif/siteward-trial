"""Identity variants must not split one site into several.

Hand example: "Quay 1245" respelled with a word joiner, soft
hyphen, right-to-left mark, no-break space, double space, tab,
case change or zero-width space is the same establishment; every
variant is refused by name and exactly one site stays stored,
under the canonical spelling.
"""

import unittest

from siteward.importing import canonical_id, identity_key
from tests.test_quarter_month import QuarterBase

BASE = "Quay 1245"
VARIANTS = [
    "Quay\u2060 1245",
    "Quay\u00ad 1245",
    "Quay\u200f 1245",
    "Quay\u00a01245",
    "Quay  1245",
    "Quay\t1245",
    "QUAY 1245",
    "Quay\u200b 1245",
    " Quay 1245 ",
]


class IdentityKeyTests(unittest.TestCase):
    def test_variants_one_key(self):
        for variant in VARIANTS:
            self.assertEqual(identity_key(variant), identity_key(BASE), repr(variant))

    def test_canonical_spelling(self):
        self.assertEqual(canonical_id("Quay\u2060\u00a0 1245"), BASE)
        self.assertEqual(canonical_id("Quay\t\t1245"), BASE)


class SiteVariantTests(QuarterBase):
    def test_site_variants_refused_one_site(self):
        status, _h, _b = self.make_site(BASE)
        self.assertTrue(str(status).startswith("303"))
        for variant in VARIANTS:
            status, _h, body = self.make_site(variant)
            self.assertFalse(str(status).startswith("303"), repr(variant))
            self.assertIn("already", body, repr(variant))
        self.assertEqual(self.sql("SELECT name FROM sites"), [(BASE,)])


if __name__ == "__main__":
    unittest.main()
