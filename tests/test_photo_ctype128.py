"""Task 128 / SW-OBS-PHOTO-CTYPE: a served photo's Content-Type comes
from the validated magic bytes (image/jpeg or image/png), never from
the browser-declared type stored at upload. A JPEG declared text/html
must be served as image/jpeg so any script in the payload stays inert
on the app origin; rows stored before the fix are covered too.
"""

import base64
import io
import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

JPEG_SCRIPT = (
    b"\xff\xd8\xff\xe0" + b"\x00" * 16 + b"<script>alert(128)</script>" + b"\xff\xd9"
)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


class DeclaredClient(Client):
    """Client whose file tuples may carry the declared Content-Type."""

    def request(self, method, path, fields=None, files=None, **kw):
        if not files:
            return super().request(method, path, fields, files, **kw)
        fields = dict(fields or {})
        if "?" in path:
            path, query = path.split("?", 1)
        else:
            query = ""
        boundary = "----sitewardtest128"
        chunks = []
        for name, value in fields.items():
            chunks.append(
                f"--{boundary}\r\nContent-Disposition: form-data; "
                f'name="{name}"\r\n\r\n{value}\r\n'.encode()
            )
        for name, value in files.items():
            filename, declared, data = value
            chunks.append(
                f"--{boundary}\r\nContent-Disposition: form-data; "
                f'name="{name}"; filename="{filename}"\r\n'
                f"Content-Type: {declared}\r\n\r\n".encode()
                + data
                + b"\r\n"
            )
        body = b"".join(chunks) + f"--{boundary}--\r\n".encode()
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": query,
            "CONTENT_LENGTH": str(len(body)),
            "CONTENT_TYPE": f"multipart/form-data; boundary={boundary}",
            "wsgi.input": io.BytesIO(body),
            "HTTP_HOST": "127.0.0.1:8761",
            "HTTP_ORIGIN": "http://127.0.0.1:8761",
        }
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)

        payload = b"".join(self.app(environ, start_response))
        return (
            captured["status"],
            captured["headers"],
            payload.decode("utf-8", "replace"),
        )


class PhotoContentTypeTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = DeclaredClient(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Photo Yard 128",
                "street_address": "1 Way",
                "city": "Akron",
                "state": "OH",
                "zip": "44301",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, _b = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2026-02-01",
                "inspector": "Sara",
                "area": "Steel",
                "status": "done",
            },
        )
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self):
        os.unlink(self.db)

    def upload(self, filename, declared, data, description):
        status, _h, _b = self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "description": description,
                "location": "Bay 128",
                "severity": "high",
                "observer": "Sara",
                "observed_date": "2026-02-01",
            },
            files={"photo": (filename, declared, data)},
        )
        self.assertTrue(status.startswith("303"), status)
        conn = sqlite3.connect(self.db)
        photo_id = conn.execute("SELECT MAX(id) FROM photos").fetchone()[0]
        conn.close()
        return photo_id

    def test_jpeg_declared_text_html_served_image_jpeg(self):
        pid = self.upload(
            "evil128.jpg", "text/html", JPEG_SCRIPT, "jpeg declared html 128"
        )
        status, headers, _b = self.c.request("GET", f"/photos/{pid}")
        self.assertTrue(status.startswith("200"), status)
        self.assertEqual(headers.get("Content-Type"), "image/jpeg")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertTrue(headers.get("Content-Disposition", "").startswith("inline"))
        status, headers, _b = self.c.request("GET", f"/photos/{pid}?download=1")
        self.assertEqual(headers.get("Content-Type"), "image/jpeg")
        self.assertTrue(headers.get("Content-Disposition", "").startswith("attachment"))

    def test_jpeg_declared_text_plain_served_image_jpeg(self):
        pid = self.upload(
            "phone128.jpg", "text/plain", JPEG_SCRIPT, "jpeg declared plain 128"
        )
        _s, headers, _b = self.c.request("GET", f"/photos/{pid}")
        self.assertEqual(headers.get("Content-Type"), "image/jpeg")

    def test_png_declared_text_html_served_image_png(self):
        pid = self.upload("shot128.png", "text/html", PNG, "png declared html 128")
        _s, headers, _b = self.c.request("GET", f"/photos/{pid}")
        self.assertEqual(headers.get("Content-Type"), "image/png")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")

    def test_legacy_row_never_served_as_declared_type(self):
        # A row stored before the fix: declared/stored text/html, and
        # one whose bytes are not an image at all.
        conn = sqlite3.connect(self.db)
        cur = conn.execute(
            "INSERT INTO photos(kind,filename,content_type,data) "
            "VALUES('photo','legacy128.jpg','text/html',?)",
            (JPEG_SCRIPT,),
        )
        jpeg_id = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO photos(kind,filename,content_type,data) "
            "VALUES('photo','legacy128.html','text/html',?)",
            (b"<script>alert(128)</script>",),
        )
        html_id = cur.lastrowid
        conn.commit()
        conn.close()
        _s, headers, _b = self.c.request("GET", f"/photos/{jpeg_id}")
        self.assertEqual(headers.get("Content-Type"), "image/jpeg")
        _s, headers, _b = self.c.request("GET", f"/photos/{html_id}")
        self.assertEqual(headers.get("Content-Type"), "application/octet-stream")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")


if __name__ == "__main__":
    unittest.main()
