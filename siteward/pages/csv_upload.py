"""Shared CSV upload decoding for import pages.

The manager chooses the encoding; it is never guessed, and a
file that does not decode in the chosen encoding imports
nothing. Each import page keeps its own invalid-file wording
through the suffix it passes.
"""

from .common import Fields, Files


def decode_csv_upload(
    f: Fields, files: Files, invalid_suffix: str
) -> tuple[str, str, list[str]]:
    encoding = f.get("encoding", "").strip()
    upload = files.get("file")
    errors: list[str] = []
    if encoding not in ("utf-8", "windows-1256"):
        errors.append(
            "Choose the file encoding (UTF-8 or Windows-1256); it is never guessed."
        )
    if upload is None:
        errors.append("Choose a CSV file to import.")
    text = ""
    if not errors and upload is not None:
        try:
            text = upload[2].decode("utf-8-sig" if encoding == "utf-8" else "cp1256")
        except UnicodeDecodeError:
            errors.append(
                f"The file is not valid {encoding}; nothing was imported."
                + invalid_suffix
            )
    return encoding, text, errors
