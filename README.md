# csvrescue

[![CI](https://github.com/abhishekvirmani1710/csvrescue/actions/workflows/ci.yml/badge.svg)](https://github.com/abhishekvirmani1710/csvrescue/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Someone opened your CSV in a spreadsheet, saved it and sent it back. What did that break?**

Spreadsheets quietly rewrite CSV files. `00417` becomes `417`, a 19-digit ID becomes `8.41235E+18`, `MARCH1` becomes `1-Mar` and `Café` becomes `CafÃ©`. `csvrescue` finds the damage and undoes it, **while keeping the edits people made on purpose**.

```console
$ csvrescue examples/original.csv examples/returned.csv
DAMAGED   sku: leading zeros lost (3)
          row 2: "00417" -> "417"
          row 3: "00982" -> "982"
          row 4: "01733" -> "1733"
DAMAGED   zip: leading zeros lost (2)
          row 2: "02134" -> "2134"
          row 4: "00501" -> "501"
DAMAGED   barcode: scientific notation (5)
          row 2: "8412345678901234567" -> "8.41235E+18"
          row 3: "8412345678901234575" -> "8.41235E+18"
          row 4: "8412345678901234583" -> "8.41235E+18"
DAMAGED   code: turned into a date (3)
          row 2: "MARCH1" -> "1-Mar"
          row 3: "3-4" -> "4-Mar"
          row 4: "SEPT2" -> "2-Sep"
DAMAGED   name: scrambled text (2)
          row 2: "Café table" -> "CafÃ© table"
          row 4: "Crème lamp" -> "CrÃ¨me lamp"
HARMLESS  price: number format (3)
          row 2: "49.50" -> "49.5"
          row 5: "310.00" -> "310"
          row 6: "88.00" -> "88"
HARMLESS  ordered: date format (5)
          row 2: "2026-01-05" -> "1/5/2026"
          row 3: "2026-01-06" -> "1/6/2026"
          row 4: "2026-02-11" -> "2/11/2026"
EDITED    price: edited (1)
          row 3: "120.00" -> "115"
EDITED    name: edited (1)
          row 5: "Desk" -> "Standing desk"

15 damaged, 2 edited, 8 reformatted.
```

Add `--repair fixed.csv` to write a new file with the damaged values put back. The new price and the new name stay.

## Install

Needs Python 3.9 or later, and nothing else.

```bash
pip install git+https://github.com/abhishekvirmani1710/csvrescue
```

## Use

**You have the original.** This is the reliable way: every change is found, and damage can be undone.

```bash
csvrescue original.csv returned.csv
csvrescue original.csv returned.csv --repair fixed.csv
csvrescue original.csv returned.csv --key id --repair fixed.csv   # rows were sorted, added or removed
```

**You only have one file.** The tool looks for signs of damage. It can't restore values that are gone.

```bash
csvrescue suspicious.csv
```

The exit code is 0 for no damage, 1 for damage and 2 for unusable input, so a script can stop a damaged file before it is imported. `--strict` also fails on possible damage, `--json` prints a report for other programs, and `--hide-values` keeps private data out of logs.

## What it finds

| Damage | Example | With the original | From one file |
|---|---|---|---|
| Leading zeros lost | `00417` → `417` | Yes | Possible, in columns named like a code |
| Scientific notation | `8412345678901234567` → `8.41235E+18` | Yes | Yes |
| Long numbers rounded | `1234567890123456789` → `1234567890123450000` | Yes | Yes |
| Codes turned into dates | `MARCH1` → `1-Mar`, `3-4` → `4-Mar` | Yes | Yes, when the rest of the column is not dates |
| Scrambled text | `Café` → `CafÃ©` | Yes | Yes |
| Error values | `#REF!`, `#VALUE!`, `####` | Yes | Yes |
| Text cut at 32,767 characters | | Yes | Yes |
| File cut at 65,536 or 1,048,576 rows | | As missing rows, with `--key` | Yes |

Changes that lose nothing, such as `49.50` → `49.5` or a different date format, are reported as harmless. `--repair` puts the original spelling back for those too.

## How far to trust it

- It was tested on a 3,000-row file that LibreOffice really damaged. All 6,330 damaged values were restored and the result matched the original. **It has not been tested on files saved by Excel itself**; those cases follow Excel's documented behaviour.
- If rows seem to have moved, it stops and asks for `--key` rather than guess. A few rows that look out of place are listed and left alone.
- A damaged long ID can't be used as a `--key`, because several IDs can shorten to the same value.
- An edit that looks exactly like damage, such as `00417` changed to `417` on purpose, is treated as damage. Read the report before you use a repaired file.
- It reads CSV files, not `.xlsx`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
