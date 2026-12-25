"""Look for spreadsheet damage in one file, without the original."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence, Tuple

from .table import Table
from .values import INTEGER, SCIENTIFIC, is_error, is_short_date, number, unscramble

ROW_LIMITS = {1_048_576: "current Excel versions", 65_536: "the old .xls format"}
CELL_LIMIT = 32_767
CODE_NAME = re.compile(
    r"(?:^|[^a-z])(?:zip|sku|ean|upc|fax|gtin|isbn)|zip[ _-]?code|phone|mobile|barcode|fips|"
    r"pincode|account|acct|routing|code$", re.I)


@dataclass
class Finding:
    kind: str
    column: str
    count: int
    certain: bool  # False when there could be an innocent explanation
    detail: str
    # (row number as a spreadsheet shows it, value)
    examples: List[Tuple[int, str]] = field(default_factory=list)


Cells = Sequence[Tuple[int, str]]


def _finding(kind: str, column: str, cells: Cells, certain: bool, detail: str) -> Finding:
    return Finding(kind, column, len(cells), certain, detail, list(cells[:3]))


def _scientific(column: str, cells: Cells) -> Optional[Finding]:
    hits = [c for c in cells if SCIENTIFIC.fullmatch(c[1])]
    # Measurements such as 1.5E+10 are fine next to other decimals.
    decimals = sum(1 for _, v in cells
                   if not INTEGER.fullmatch(v) and not SCIENTIFIC.fullmatch(v)
                   and number(v) is not None)
    if not hits or decimals:
        return None
    # 1.00E+05 may well have been exactly 100000, so nothing need be lost.
    exact = all(not re.sub(r"[^\d]", "", v.split("E")[0])[1:].strip("0") for _, v in hits)
    return _finding("scientific notation", column, hits, not exact,
                    "round numbers were rewritten; check that they were not longer" if exact
                    else "long numbers were shortened and their last digits are gone")


def _rounded(column: str, cells: Cells) -> Optional[Finding]:
    long = [c for c in cells if INTEGER.fullmatch(c[1]) and len(c[1].lstrip("-0")) > 15]
    if not long or any(v.lstrip("-0")[15:].strip("0") for _, v in long):
        return None
    # Each extra zero happens by chance one time in ten.
    if sum(len(v.lstrip("-0")) - 15 for _, v in long) < 4:
        return None
    return _finding("long number rounded", column, long, True,
                    "every digit after the 15th is zero")


def _zeros(column: str, cells: Cells) -> Optional[Finding]:
    values = [c for c in cells if INTEGER.fullmatch(c[1]) and not c[1].startswith("-")]
    if len(values) < 5 or len(values) < 0.9 * len(cells) or not CODE_NAME.search(column):
        return None
    if any(v.startswith("0") for _, v in values):
        return None
    usual, share = Counter(len(v) for _, v in values).most_common(1)[0]
    short = [c for c in values if len(c[1]) < usual]
    if not short or share < 0.6 * len(values) or any(len(v) > usual for _, v in values):
        return None
    return _finding("leading zeros lost", column, short, False,
                    f"most values have {usual} digits, but these are shorter")


def _dates(column: str, cells: Cells) -> Optional[Finding]:
    hits = [c for c in cells if is_short_date(c[1])]
    if not hits or len(hits) > 0.95 * len(cells):
        return None
    return _finding("turned into a date", column, hits, len(hits) <= 0.5 * len(cells),
                    "dates in a column that otherwise holds something else")


def _errors(column: str, cells: Cells) -> Optional[Finding]:
    hits = [c for c in cells if is_error(c[1])]
    only_na = all(v == "#N/A" for _, v in hits)
    return _finding("error value", column, hits, not only_na,
                    "spreadsheet errors were saved as data") if hits else None


def _scrambled(column: str, cells: Cells) -> Optional[Finding]:
    hits = [c for c in cells if "\ufffd" in c[1] or unscramble(c[1]) is not None]
    return _finding("scrambled text", column, hits, True,
                    "accents or symbols were saved with the wrong encoding") if hits else None


def _cut_off(column: str, cells: Cells) -> Optional[Finding]:
    hits = [c for c in cells if len(c[1]) == CELL_LIMIT]
    return _finding("cut-off text", column, hits, True,
                    f"text stops at Excel's limit of {CELL_LIMIT:,} characters") if hits else None


CHECKS: List[Callable[[str, Cells], Optional[Finding]]] = [
    _scientific, _rounded, _zeros, _dates, _errors, _scrambled, _cut_off]


def scan(table: Table) -> List[Finding]:
    findings: List[Finding] = []
    total = len(table.rows) + 1
    if total in ROW_LIMITS:
        findings.append(Finding(
            "cut-off file", "(whole file)", 1, True,
            f"exactly {total:,} rows, the limit of {ROW_LIMITS[total]}; "
            "later rows are probably missing"))
    width = len(table.header)
    ragged = [(i, f"{len(r)} columns") for i, r in enumerate(table.rows, 2) if len(r) != width]
    if ragged:
        findings.append(_finding("shifted columns", "(whole file)", ragged, False,
                                 f"these rows do not have {width} columns"))
    for index, name in enumerate(table.header):
        cells = [(i, r[index].strip()) for i, r in enumerate(table.rows, 2)
                 if index < len(r) and r[index].strip()]
        label = name.strip() or f"column {index + 1}"
        findings.extend(f for check in CHECKS if (f := check(label, cells)))
    return findings
