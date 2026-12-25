"""Compare a file with its original, and put damaged values back."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .table import Table, TableError
from .values import classify


@dataclass
class Change:
    kind: str
    damaged: bool
    row: int  # in the returned file, as a spreadsheet shows it
    column: str
    before: str
    after: str


@dataclass
class Comparison:
    changes: List[Change] = field(default_factory=list)
    missing_rows: List[int] = field(default_factory=list)  # rows of the original
    added_rows: List[int] = field(default_factory=list)  # rows of the returned file
    missing_columns: List[str] = field(default_factory=list)
    # Rows so different that they may not be the same row; never repaired.
    unsure_rows: List[int] = field(default_factory=list)
    repaired: Optional[Table] = None

    @property
    def damaged(self) -> List[Change]:
        return [c for c in self.changes if c.damaged]


def _names(header: List[str]) -> List[str]:
    """Column names made unique, so that repeated names still line up."""
    seen: Dict[str, int] = {}
    names = []
    for raw in header:
        name = raw.strip()
        seen[name] = seen.get(name, 0) + 1
        names.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    return names


def _cell(row: List[str], index: int) -> str:
    return row[index] if index < len(row) else ""


def _by_key(before: Table, after: Table, a: int, b: int, key: str) -> List[Tuple[int, int]]:
    """Match rows on a column, allowing for keys that were damaged themselves."""
    def index(table: Table, column: int) -> Dict[str, int]:
        found: Dict[str, int] = {}
        for i, row in enumerate(table.rows):
            value = _cell(row, column).strip()
            if value in found:
                raise TableError(f"column {key!r} has repeated values, so rows cannot be "
                                 "matched on it. Choose another column with --key.")
            found[value] = i
        return found

    left, right = index(before, a), index(after, b)
    pairs = [(i, right.pop(value)) for value, i in left.items() if value in right]
    used = {i for i, _ in pairs}
    # Leading zeros are the only damage that still points to one single row.
    stripped: Dict[str, List[int]] = {}
    for value, i in left.items():
        if i not in used and value.isdigit():
            stripped.setdefault(value.lstrip("0") or "0", []).append(i)
    for value, j in right.items():
        match = stripped.get(value, []) if value.isdigit() else []
        if len(match) == 1:
            pairs.append((match[0], j))
    return sorted(pairs, key=lambda p: p[1])


def compare(before: Table, after: Table, key: Optional[str] = None) -> Comparison:
    names_a, names_b = _names(before.header), _names(after.header)
    shared = [(names_a.index(n), j, n) for j, n in enumerate(names_b) if n in names_a]
    if not shared:
        raise TableError("the two files have no column names in common")
    if key is not None:
        if key not in names_a or key not in names_b:
            raise TableError(f"no column {key!r} in both files. Columns: {', '.join(names_a)}")
        pairs = _by_key(before, after, names_a.index(key), names_b.index(key), key)
    elif len(before.rows) == len(after.rows):
        pairs = [(i, i) for i in range(len(before.rows))]
    else:
        raise TableError(f"the files have different numbers of rows ({len(before.rows):,} and "
                         f"{len(after.rows):,}). Use --key COLUMN to say how rows match.")

    result = Comparison(missing_columns=[n for n in names_a if n not in names_b])
    rows = [list(r) for r in after.rows]
    for i, j in pairs:
        found = []
        for a, b, name in shared:
            old, new = _cell(before.rows[i], a), _cell(after.rows[j], b)
            if old != new:
                found.append((b, Change(*classify(old, new), j + 2, name, old, new)))
        result.changes.extend(change for _, change in found)
        edited = sum(change.kind == "edited" for _, change in found)
        if key is None and len(shared) > 1 and edited >= len(shared) / 2:
            result.unsure_rows.append(j + 2)
            continue
        for b, change in found:
            if change.kind != "edited":
                rows[j].extend([""] * (b + 1 - len(rows[j])))
                rows[j][b] = change.before
    if len(result.unsure_rows) > max(1, 0.1 * len(pairs)):
        raise TableError("the rows seem to be in a different order. Use --key COLUMN to say "
                         "how rows match.")
    matched_a, matched_b = {i for i, _ in pairs}, {j for _, j in pairs}
    result.missing_rows = [i + 2 for i in range(len(before.rows)) if i not in matched_a]
    result.added_rows = [j + 2 for j in range(len(after.rows)) if j not in matched_b]
    # Written in the original's style, so the file can go back where it came from.
    result.repaired = Table(list(after.header), rows, before.delimiter, before.encoding,
                            before.newline)
    return result
