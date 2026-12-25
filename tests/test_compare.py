import random

import pytest

from csvrescue import Table, TableError, compare

HEADER = ["id", "zip", "name", "price"]
ROWS = [[f"{i:05d}", f"{i * 37 % 100000:05d}", f"Caf\u00e9 {i}", f"{i}.50"] for i in range(1, 60)]


def damage(rows):
    return [[a.lstrip("0"), z.lstrip("0"), n.replace("\u00e9", "\u00c3\u00a9"), p[:-1]]
            for a, z, n, p in rows]


def test_identical_files():
    result = compare(Table(HEADER, ROWS), Table(HEADER, ROWS))
    assert not result.changes and result.repaired.rows == ROWS


def test_repair_undoes_damage_and_keeps_edits():
    after = damage(ROWS)
    after[4][3] = "99"
    result = compare(Table(HEADER, ROWS), Table(HEADER, after))
    expected = [list(r) for r in ROWS]
    expected[4][3] = "99"
    assert result.repaired.rows == expected
    assert [c.after for c in result.changes if c.kind == "edited"] == ["99"]


def test_sorted_file_is_refused_without_a_key():
    after = damage(ROWS)
    random.Random(1).shuffle(after)
    with pytest.raises(TableError, match="different order"):
        compare(Table(HEADER, ROWS), Table(HEADER, after))


def test_sorted_file_is_repaired_with_a_damaged_key():
    after = damage(ROWS)
    random.Random(1).shuffle(after)
    result = compare(Table(HEADER, ROWS), Table(HEADER, after), key="id")
    assert sorted(result.repaired.rows) == ROWS


def test_key_of_only_zeros_is_matched():
    before = Table(["id", "v"], [["000", "a"], ["001", "b"]])
    result = compare(before, Table(["id", "v"], [["1", "b"], ["0", "a"]]), key="id")
    assert result.repaired.rows == [["001", "b"], ["000", "a"]]
    assert not result.missing_rows and not result.added_rows


def test_two_swapped_rows_are_left_alone():
    header, long = ["ref", "a", "b"], ["8412345678901234567", "8412345678901234599"]
    rows = [[long[i % 2], f"a{i}", f"b{i}"] for i in range(40)]
    after = [["8.41235E+18", a, b] for _, a, b in rows]
    after[0], after[1] = after[1], after[0]
    with pytest.raises(TableError):  # more than one unsure row in a small file is too many
        compare(Table(header, rows[:10]), Table(header, after[:10]))
    result = compare(Table(header, rows), Table(header, after))
    assert result.unsure_rows == [2, 3]
    assert result.repaired.rows[0][0] == "8.41235E+18" and result.repaired.rows[2] == rows[2]


def test_added_removed_and_reordered():
    before = Table(HEADER, ROWS)
    after = Table(["price", "id", "note"], [[r[3], r[0], "n"] for r in ROWS[1:]] + [["1", "x", ""]])
    with pytest.raises(TableError, match="--key"):
        compare(Table(HEADER, ROWS[:5]), Table(HEADER, ROWS[:4]))
    result = compare(before, after, key="id")
    assert result.missing_rows == [2] and result.added_rows == [60]
    assert result.missing_columns == ["zip", "name"] and not result.changes


def test_bad_keys():
    table = Table(["a", "b"], [["1", "x"], ["1", "y"]])
    with pytest.raises(TableError, match="repeated"):
        compare(table, table, key="a")
    with pytest.raises(TableError, match="no column"):
        compare(table, table, key="zzz")
    with pytest.raises(TableError, match="in common"):
        compare(table, Table(["c"], [["1"]]))


def test_ambiguous_damaged_key_is_not_guessed():
    before = Table(["id", "v"], [["01", "a"], ["001", "b"]])
    result = compare(before, Table(["id", "v"], [["1", "a"]]), key="id")
    assert result.missing_rows == [2, 3] and result.added_rows == [2]
