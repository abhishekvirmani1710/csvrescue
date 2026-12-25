"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from typing import Dict, List, Optional

from . import __version__
from .compare import Comparison, compare
from .scan import Finding, scan
from .table import TableError, read_table, write_table


def _show(value: str, hide: bool) -> str:
    """Make a value safe to print: no control characters, not too long."""
    if hide:
        return "(hidden)"
    text = "".join(c if c.isprintable() else "\ufffd" for c in value)
    return f'"{text[:39]}…"' if len(text) > 40 else f'"{text}"'


def _name(value: str) -> str:
    return _show(value, False)[1:-1]


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="csvrescue",
        description="Find and undo the damage spreadsheets do to CSV files. Give one file to "
                    "look for damage, or the original and the returned file to see exactly "
                    "what changed.",
        epilog="Exit codes: 0 no damage, 1 damage found, 2 the input could not be used.",
    )
    p.add_argument("file", help="the CSV to check, or the original when two files are given")
    p.add_argument("returned", nargs="?", help="the same CSV after someone opened and saved it")
    p.add_argument("--key", metavar="COL", help="match rows on this column, not on position")
    p.add_argument("--repair", metavar="OUT",
                   help="write a new file with the damage undone and real edits kept")
    p.add_argument("--hide-values", action="store_true",
                   help="leave cell values out of the report, for logs others can read")
    p.add_argument("--strict", action="store_true", help="also fail on possible damage")
    p.add_argument("--json", action="store_true", help="print the report as JSON")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _print_scan(findings: List[Finding], hide: bool) -> None:
    for f in findings:
        label = "DAMAGED " if f.certain else "POSSIBLE"
        print(f"{label}  {_name(f.column)}: {f.kind} ({f.count:,})")
        print(f"          {f.detail}")
        for row, value in f.examples:
            print(f"          row {row}: {_show(value, hide)}")
    certain = sum(f.certain for f in findings)
    if certain:
        print("\nThis file is damaged. The lost values can only come from the original: "
              "\n  csvrescue original.csv this-file.csv --repair fixed.csv")
    elif findings:
        print("\nPossible damage. Compare with the original to be sure.")
    else:
        print("No spreadsheet damage found.")


def _print_comparison(result: Comparison, hide: bool) -> None:
    groups: Dict[tuple, list] = {}
    for c in result.changes:
        groups.setdefault((not c.damaged, c.column, c.kind), []).append(c)
    for (harmless, column, kind), items in sorted(groups.items(), key=lambda g: g[0][0]):
        label = "DAMAGED " if not harmless else "EDITED  " if kind == "edited" else "HARMLESS"
        print(f"{label}  {_name(column)}: {kind} ({len(items):,})")
        for c in items[:3]:
            print(f"          row {c.row}: {_show(c.before, hide)} -> {_show(c.after, hide)}")
    if result.missing_rows:
        print(f"MISSING   {len(result.missing_rows):,} rows of the original are gone")
    if result.added_rows:
        print(f"ADDED     {len(result.added_rows):,} rows are not in the original")
    if result.missing_columns:
        print(f"MISSING   columns: {', '.join(map(_name, result.missing_columns))}")
    if result.unsure_rows:
        shown = ", ".join(map(str, result.unsure_rows[:5]))
        print(f"UNSURE    rows {shown} changed so much that they may have moved; not repaired")
    kinds = Counter("damaged" if c.damaged else "edited" if c.kind == "edited" else "reformatted"
                    for c in result.changes)
    if result.changes:
        print()
    print(", ".join(f"{kinds[k]:,} {k}" for k in ("damaged", "edited", "reformatted")) + ".")


def _comparison_json(result: Comparison, hide: bool) -> dict:
    changes = [dict(vars(c)) for c in result.changes]
    if hide:
        for c in changes:
            del c["before"], c["after"]
    return {"changes": changes, "missing_rows": result.missing_rows,
            "added_rows": result.added_rows, "missing_columns": result.missing_columns,
            "unsure_rows": result.unsure_rows}


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = parser()
    args = p.parse_args(argv)
    if not args.returned and (args.repair or args.key):
        p.error("--repair and --key need two files: the original and the returned one")
    try:
        first = read_table(args.file)
        if not args.returned:
            findings = scan(first)
            if args.json:
                items = [dict(vars(f)) for f in findings]
                if args.hide_values:
                    for item in items:
                        item["examples"] = [row for row, _ in item["examples"]]
                print(json.dumps({"findings": items}, indent=2))
            else:
                _print_scan(findings, args.hide_values)
            return int(any(f.certain or args.strict for f in findings))

        result = compare(first, read_table(args.returned), args.key)
        if args.json:
            print(json.dumps(_comparison_json(result, args.hide_values), indent=2))
        else:
            _print_comparison(result, args.hide_values)
        if args.repair:
            write_table(result.repaired, args.repair)
            print(f"csvrescue: wrote {args.repair}", file=sys.stderr)
        return int(bool(result.damaged or result.missing_rows))
    except TableError as exc:
        print(f"csvrescue: error: {exc}", file=sys.stderr)
        return 2
