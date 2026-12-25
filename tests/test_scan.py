import pytest

from csvrescue import Table, scan


def kinds(column, values, name="code"):
    return [(f.kind, f.certain) for f in scan(Table([name], [[v] for v in values]))]


def test_clean_file():
    rows = [["00417", "Café", "49.50", "2026-01-05", "8412345678901234567"]] * 20
    assert scan(Table(["sku", "name", "price", "day", "barcode"], rows)) == []


@pytest.mark.parametrize("name, values, expected", [
    ("id", ["8.41235E+18", "8.41236E+18"], [("scientific notation", True)]),
    ("salary", ["95000", "1.00E+05"], [("scientific notation", False)]),
    ("energy", ["1.5E+10", "2.25", "0.1"], []),
    ("id", ["1234567890123450000", "1234567890123460000"], [("long number rounded", True)]),
    ("id", ["1234567890123450"], []),  # one zero can be chance
    ("zip", ["2134", "90210", "60614", "73301", "10001"], [("leading zeros lost", False)]),
    ("count", ["2134", "90210", "60614", "73301", "10001"], []),
    ("mean_temp", ["9", "21", "22", "23", "24"], []),
    ("gene", ["TP53", "2-Sep", "BRCA1"], [("turned into a date", True)]),
    ("month", ["Jan-24", "Feb-24", "Mar-24"], []),
    ("name", ["Bob", "CafÃ©"], [("scrambled text", True)]),
    ("total", ["5", "#REF!"], [("error value", True)]),
    ("total", ["5", "#N/A"], [("error value", False)]),
    ("notes", ["ok", "x" * 32767], [("cut-off text", True)]),
])
def test_checks(name, values, expected):
    assert kinds(name, values, name) == expected


def test_row_limit():
    findings = scan(Table(["n"], [["a"]] * 65_535))
    assert [(f.kind, f.certain) for f in findings] == [("cut-off file", True)]


def test_shifted_columns():
    findings = scan(Table(["a", "b"], [["x", "y"], ["x", "y", "z"]]))
    assert findings[0].kind == "shifted columns" and findings[0].examples == [(3, "3 columns")]
