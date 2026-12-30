"""Multipart form parsing and photo checks."""

import binascii
import re

Fields = dict[str, str]
Files = dict[str, tuple[str, str, bytes]]


def parse_multipart(body: bytes, content_type: str) -> tuple[Fields, Files, list[str]]:
    """Fields, files, and names sent more than once with different
    values. A repeated field carrying two different values is
    ambiguous — neither the first nor the last may silently win —
    so the caller refuses the submission naming those fields. The
    same value sent twice is one submission, kept once."""
    match = re.search(r"boundary=(.+)", content_type or "")
    fields: Fields = {}
    files: Files = {}
    conflicts: list[str] = []
    if not match:
        return fields, files, conflicts
    boundary = match.group(1).strip().strip('"').encode()
    for part in body.split(b"--" + boundary):
        if b"\r\n\r\n" not in part:
            continue
        head, data = part.split(b"\r\n\r\n", 1)
        if data.endswith(b"\r\n"):
            data = data[:-2]
        head_text = _decode_strict(head)
        name_m = re.search(r'name="([^"]+)"', head_text)
        if not name_m:
            continue
        name = name_m.group(1)
        file_m = re.search(r'filename="([^"]*)"', head_text)
        type_m = re.search(r"Content-Type:\s*([^\r\n]+)", head_text, re.I)
        if file_m is not None:
            if file_m.group(1):
                upload = (
                    file_m.group(1),
                    type_m.group(1).strip() if type_m else "application/octet-stream",
                    data,
                )
                if name in files and files[name] != upload and name not in conflicts:
                    conflicts.append(name)
                files.setdefault(name, upload)
        else:
            value = _decode_strict(data)
            if name in fields and fields[name] != value and name not in conflicts:
                conflicts.append(name)
            fields.setdefault(name, value)
    return fields, files, conflicts


def _photo_content_type(data: bytes) -> str:
    """Served type from the validated magic bytes, never the declared
    upload type: a JPEG declared text/html is still image/jpeg, so a
    script in the payload stays inert on the app origin. Anything
    that is not a JPEG/PNG photo is an opaque download."""
    data = bytes(data)
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    return "application/octet-stream"


def _whole_photo(data: bytes) -> bool:
    """A photo is the whole file, not just its signature: a JPEG
    carries its end-of-image marker last, and a PNG is a sequence of
    CRC-valid chunks starting with IHDR and ending with IEND at the
    exact end of the file. A signature followed by padding, a
    truncated upload, or bytes after the end marker is refused at
    the door instead of being stored as evidence that shows
    nothing."""
    data = bytes(data)
    if data[:3] == b"\xff\xd8\xff":
        return len(data) >= 4 and data[-2:] == b"\xff\xd9"
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    pos = 8
    first = True
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos : pos + 4], "big")
        kind = data[pos + 4 : pos + 8]
        end = pos + 8 + length
        if end + 4 > len(data):
            return False
        crc = int.from_bytes(data[end : end + 4], "big")
        if binascii.crc32(data[pos + 4 : end]) & 0xFFFFFFFF != crc:
            return False
        if first and kind != b"IHDR":
            return False
        first = False
        pos = end + 4
        if kind == b"IEND":
            return length == 0 and pos == len(data)
    return False


def _decode_strict(data: bytes) -> str:
    """UTF-8 strict; Windows-1256 strict as the only fallback."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1256")
