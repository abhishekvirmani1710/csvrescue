import json
from pathlib import Path

import pytest

from csvrescue import read_table
from csvrescue.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
ORIGINAL, RETURNED = str(EXAMPLES / "original.csv"), str(EXAMPLES / "returned.csv")


def test_exit_codes(capsys):
    assert main([ORIGINAL]) == 0
    assert main([RETURNED]) == 1
    assert main([ORIGINAL, ORIGINAL]) == 0
    assert main([ORIGINAL, RETURNED]) == 1
    assert main(["missing.csv"]) == 2
    assert "missing.csv" in capsys.readouterr().err


def test_repair_writes_a_new_file_and_never_overwrites(tmp_path, capsys):
    out = tmp_path / "fixed.csv"
    main([ORIGINAL, RETURNED, "--repair", str(out)])
    fixed, original = read_table(str(out)), read_table(ORIGINAL)
    assert [r[:4] for r in fixed.rows] == [r[:4] for r in original.rows]
    assert fixed.rows[1][5] == "115" and fixed.rows[3][4] == "Standing desk"
    content = out.read_bytes()
    assert main([ORIGINAL, RETURNED, "--repair", str(out)]) == 2
    assert out.read_bytes() == content and "already exists" in capsys.readouterr().err


@pytest.mark.parametrize("args", [[RETURNED], [ORIGINAL, RETURNED], [RETURNED, "--json"],
                                  [ORIGINAL, RETURNED, "--json"]])
def test_values_can_be_hidden(args, capsys):
    main([*args, "--hide-values"])
    out = capsys.readouterr().out
    assert "8.41235" not in out and "Desk" not in out and "table" not in out


def test_json(capsys):
    main([ORIGINAL, RETURNED, "--json"])
    assert len([c for c in json.loads(capsys.readouterr().out)["changes"] if c["damaged"]]) == 15


def test_strict(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("zip,n\n2134,a\n90210,b\n60614,c\n73301,d\n10001,e\n")
    assert main([str(path)]) == 0
    assert main([str(path), "--strict"]) == 1


def test_control_codes_are_not_printed(tmp_path, capsys):
    path = tmp_path / "a.csv"
    path.write_text("\x1b[2Jname,b\nCaf\u00c3\u00a9 \x1b[31m,x\n", encoding="utf-8")
    main([str(path)])
    assert "\x1b" not in capsys.readouterr().out


@pytest.mark.parametrize("data, encoding, delimiter", [
    ("a,b\ncaf\u00e9,1\n".encode(), "utf-8", ","),
    ("a;b\ncaf\u00e9;1,5\n".encode("cp1252"), "cp1252", ";"),
    ("a\tb\ncaf\u00e9\t1\n".encode("utf-16"), "utf-16", "\t"),
    ("a|b\ncaf\u00e9|1\n".encode("utf-8-sig"), "utf-8-sig", "|"),
])
def test_encodings_and_delimiters(tmp_path, data, encoding, delimiter):
    path = tmp_path / "a.csv"
    path.write_bytes(data)
    table = read_table(str(path))
    assert (table.header, table.rows[0][0]) == (["a", "b"], "caf\u00e9")
    assert (table.encoding, table.delimiter) == (encoding, delimiter)


@pytest.mark.parametrize("data", [b"", b"\n\n", b"PK\x03\x04zip", b"a,b\n\x00\x00"])
def test_unusable_files(tmp_path, data):
    path = tmp_path / "a.csv"
    path.write_bytes(data)
    assert main([str(path)]) == 2


def test_repair_needs_two_files():
    with pytest.raises(SystemExit):
        main([RETURNED, "--repair", "x.csv"])
