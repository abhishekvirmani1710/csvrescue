"""Read and write CSV files without changing any value."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from typing import List

DELIMITERS = ",;\t|"
csv.field_size_limit(10_000_000)


class TableError(Exception):
    """The file could not be used. The message is shown to the user."""


@dataclass
class Table:
    header: List[str]
    rows: List[List[str]] = field(default_factory=list)
    delimiter: str = ","
    encoding: str = "utf-8"
    newline: str = "\n"


def _decode(raw: bytes) -> "tuple[str, str]":
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", "replace"), "utf-16"
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", "replace"), "utf-8-sig"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        # What Excel on Windows writes for "CSV (Comma delimited)".
        return raw.decode("cp1252", "replace"), "cp1252"


def _delimiter(text: str) -> str:
    """Pick the delimiter that splits the first rows most consistently."""
    best, best_score = ",", 0.0
    sample = "".join(text.splitlines(keepends=True)[:50])
    for candidate in DELIMITERS:
        try:
            widths = [len(r) for r in csv.reader(io.StringIO(sample), delimiter=candidate) if r]
        except csv.Error:
            continue
        if not widths or widths[0] < 2:
            continue
        score = sum(w == widths[0] for w in widths) / len(widths) + widths[0] / 1000
        if score > best_score:
            best, best_score = candidate, score
    return best


def read_table(path: str) -> Table:
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise TableError(f"{path}: {exc.strerror or exc}") from exc
    if raw.startswith(b"PK\x03\x04") or raw.startswith(b"\xd0\xcf\x11\xe0"):
        raise TableError(f"{path}: this is a spreadsheet file, not a CSV. Save it as CSV first.")
    text, encoding = _decode(raw)
    if "\x00" in text:
        raise TableError(f"{path}: this does not look like a text file")
    delimiter = _delimiter(text)
    try:
        rows = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter) if r]
    except csv.Error as exc:
        raise TableError(f"{path}: not readable as CSV ({exc})") from exc
    if not rows:
        raise TableError(f"{path}: file is empty")
    return Table(rows[0], rows[1:], delimiter, encoding, "\r\n" if "\r\n" in text else "\n")


def write_table(table: Table, path: str) -> None:
    """Write a new file. An existing file is never overwritten."""
    try:
        with open(path, "x", encoding=table.encoding, newline="") as handle:
            out = csv.writer(handle, delimiter=table.delimiter, lineterminator=table.newline)
            out.writerow(table.header)
            out.writerows(table.rows)
    except FileExistsError:
        raise TableError(f"{path}: already exists; choose a new file name") from None
    except (OSError, UnicodeEncodeError) as exc:
        raise TableError(f"{path}: could not be written ({exc})") from exc
