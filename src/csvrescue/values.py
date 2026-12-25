"""Recognise what a spreadsheet does to a single value."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import List, Optional, Tuple

MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
ERRORS = {"#REF!", "#VALUE!", "#NAME?", "#DIV/0!", "#NUM!", "#NULL!", "#N/A", "#SPILL!"}

SCIENTIFIC = re.compile(r"-?\d(?:[.,]\d+)?E\+\d{1,3}")
INTEGER = re.compile(r"-?\d+", re.ASCII)
SHORT_DATE = re.compile(r"(\d{1,2})-([A-Za-z]{3})|([A-Za-z]{3})-(\d{1,4})", re.ASCII)
NUMERIC_DATE = re.compile(r"(\d{1,4})([-/.])(\d{1,2})\2(\d{1,4})(?:[ T]\d{1,2}:\d{2}.*)?", re.ASCII)
MONTH_CODE = re.compile(r"([A-Za-z]{3,9})[-_ ]?(\d{1,4})", re.ASCII)
PAIR = re.compile(r"(\d{1,4})[-/.](\d{1,4})", re.ASCII)


def is_error(value: str) -> bool:
    text = value.strip()
    return text in ERRORS or (len(text) >= 3 and set(text) == {"#"})


def is_short_date(value: str) -> bool:
    """True for values such as 2-Sep or Mar-01."""
    match = SHORT_DATE.fullmatch(value.strip())
    return bool(match) and (match[2] or match[3]).lower() in MONTHS


def unscramble(value: str) -> Optional[str]:
    """Undo UTF-8 text that was read as Windows-1252, or return None."""
    if value.isascii():
        return None
    try:
        # Bytes that Windows-1252 leaves undefined are kept as control characters.
        raw = b"".join(
            bytes([ord(c)]) if 0x80 <= ord(c) <= 0x9F else c.encode("cp1252") for c in value)
        fixed = raw.decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return None
    return fixed if fixed != value else None


def number(value: str) -> Optional[Decimal]:
    text = value.strip()
    if re.fullmatch(r"-?\d+,\d+", text):
        text = text.replace(",", ".")
    try:
        result = Decimal(text)
    except InvalidOperation:
        return None
    # Far outside what a spreadsheet can hold, so not worth treating as a number.
    if not result.is_finite() or len(text) > 400 or abs(result.adjusted()) > 400:
        return None
    return result


def _dates(value: str) -> List[date]:
    """Every calendar date the text could mean, day-first and month-first."""
    match = NUMERIC_DATE.fullmatch(value.strip())
    if not match:
        return []
    first, middle, last = int(match[1]), int(match[3]), int(match[4])
    if len(match[1]) == 4:
        options = [(first, middle, last)]
    else:
        year = last if len(match[4]) == 4 else last + (2000 if last < 30 else 1900)
        options = [(year, first, middle), (year, middle, first)]
    found = []
    for option in options:
        try:
            found.append(date(*option))
        except ValueError:
            pass
    return found


def _became_date(before: str, after: str) -> bool:
    """A code such as MARCH1, SEPT2 or 3-4 that turned into a date."""
    text, parts = before.strip(), set()
    short = SHORT_DATE.fullmatch(after.strip())
    if short and is_short_date(after):
        parts = {int(short[1] or short[4]), MONTHS[(short[2] or short[3]).lower()]}
    options = [{d.day, d.month, d.year, d.year % 100} for d in _dates(after)]
    if parts:
        options.append(parts)
    code, pair = MONTH_CODE.fullmatch(text), PAIR.fullmatch(text)
    if code and code[1][:3].lower() in MONTHS:
        wanted = {MONTHS[code[1][:3].lower()], int(code[2])}
    elif pair:
        wanted = {int(pair[1]), int(pair[2])}
    else:
        return False
    return any(wanted <= option for option in options)


def classify(before: str, after: str) -> Tuple[str, bool]:
    """Name the difference between two values and say if information was lost.

    Anything that a spreadsheet would not do by itself is an "edited" value.
    """
    a, b = before.strip(), after.strip()
    if a == b:
        return "spacing", False
    if is_error(b) and not is_error(a):
        return "error value", True
    if "\ufffd" in b and "\ufffd" not in a or unscramble(b) == a:
        return "scrambled text", True
    if "?" in b and len(a) == len(b) and all(
            x == y or (y == "?" and not x.isascii()) for x, y in zip(a, b)):
        return "scrambled text", True
    if len(b) == 32767 and a.startswith(b):
        return "cut-off text", True
    if _became_date(a, b):
        return "turned into a date", True
    x, y = number(a), number(b)
    if x is not None and y is not None:
        whole = INTEGER.fullmatch(a)
        if x == y:
            if whole and a.lstrip("-").startswith("0") and a.lstrip("-") != "0":
                return "leading zeros lost", True
            if whole and SCIENTIFIC.fullmatch(b):
                return "scientific notation", True
            return "number format", False
        if SCIENTIFIC.fullmatch(b) and x:
            digits = len(re.sub(r"\D", "", b.split("E")[0]))
            unit = Decimal(1).scaleb(x.adjusted() - digits + 1)
            # LibreOffice rounds twice, which can move the last shown digit by one.
            if abs(x - y) <= (unit if digits > 12 else unit / 2):
                return "scientific notation", True
        if whole and len(a.lstrip("-0")) > 15 and _first_15(a) == _first_15(b):
            return "long number rounded", True
    if a.lower() == b.lower() and a.lower() in ("true", "false"):
        return "true/false format", False
    if set(_dates(a)) & set(_dates(b)):
        return "date format", False
    return "edited", False


def _first_15(value: str) -> Tuple[str, int]:
    digits = value.lstrip("-0")
    return digits[:15], len(digits) if INTEGER.fullmatch(value) else -1
