"""Observation photos must be whole image files, not just signatures.

A file that starts with the PNG signature followed by padding, or a
JPEG with no end-of-image marker, is a truncated or fake photo; the
observation door refuses it by filename and saves neither the
observation nor the photo. A structurally complete PNG and a JPEG
ending in its end marker record whole.
"""

import base64
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)
FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"A" * 64
JPEG_WHOLE = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"
JPEG_TRUNCATED = b"\xff\xd8\xff\xe0" + b"\x00" * 32


class PhotoStructureTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1))
        self.c = Client(self.app)
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay2424')")
        conn.execute(
            "INSERT INTO inspections(site_id, inspection_date, inspector,"
            " status, round_id) VALUES(1, '2046-02-03', 'Insp2424',"
            " 'done', 1)"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def counts(self) -> tuple[int, int]:
        conn = sqlite3.connect(self.db)
        obs = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        photos = conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
        conn.close()
        return obs, photos

    def add(
        self,
        filename: str,
        data: bytes,
        description: str = "guardrail pin missing2424",
    ) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "observed_date": "2046-02-03",
                "observer": "Insp2424",
                "location": "Deck2424",
                "severity": "high2424",
                "description": description,
            },
            files={"photo": (filename, data)},
        )
        return status, body

    def test_fake_and_truncated_refused_nothing_saved(self) -> None:
        for filename, data in (
            ("fake2424.png", FAKE_PNG),
            ("cut2424.jpg", JPEG_TRUNCATED),
            ("tail2424.png", PNG_1X1 + b"junk"),
        ):
            status, body = self.add(filename, data)
            self.assertTrue(status.startswith("200"), status)
            self.assertIn(filename, body)
            self.assertIn("not a JPEG or PNG photo", body)
            self.assertEqual(self.counts(), (0, 0))

    def test_whole_png_and_jpeg_record(self) -> None:
        status, _b = self.add("real2424.png", PNG_1X1)
        self.assertTrue(status.startswith("303"), status)
        status, _b = self.add(
            "real2424.jpg", JPEG_WHOLE, "guardrail pin missing2424 at gate"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 2))
        conn = sqlite3.connect(self.db)
        sizes = conn.execute(
            "SELECT filename, length(data) FROM photos ORDER BY id"
        ).fetchall()
        conn.close()
        self.assertEqual(
            sizes,
            [("real2424.png", len(PNG_1X1)), ("real2424.jpg", len(JPEG_WHOLE))],
        )


if __name__ == "__main__":
    unittest.main()
