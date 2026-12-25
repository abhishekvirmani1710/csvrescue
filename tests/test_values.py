import pytest

from csvrescue.values import classify, unscramble


@pytest.mark.parametrize("before, after, kind", [
    ("00123", "123", "leading zeros lost"),
    ("000", "0", "leading zeros lost"),
    ("8412345678901234567", "8.41235E+18", "scientific notation"),
    ("123456789012", "1.23457E+11", "scientific notation"),
    ("5989603396867797108", "5.9896033968678E+018", "scientific notation"),  # LibreOffice
    ("5592855099802014780", "5.59285509980202E+018", "scientific notation"),
    ("1234567890123456789", "1234567890123450000", "long number rounded"),
    ("MARCH1", "1-Mar", "turned into a date"),
    ("SEPT2", "2-Sep", "turned into a date"),
    ("3-4", "4-Mar", "turned into a date"),
    ("3/4", "3/4/2026", "turned into a date"),
    ("Café", "CafÃ©", "scrambled text"),
    ("Łódź", "?ód?", "scrambled text"),
    ("José", "Jos\ufffd", "scrambled text"),
    ("=A1", "#REF!", "error value"),
    ("12345", "#####", "error value"),
    ("x" * 40000, "x" * 32767, "cut-off text"),
])
def test_damage(before, after, kind):
    assert classify(before, after) == (kind, True)


@pytest.mark.parametrize("before, after, kind", [
    ("49.50", "49.5", "number format"),
    ("1.5", "1,5", "number format"),
    ("2026-01-05", "1/5/2026", "date format"),
    ("2026-01-05", "05.01.2026", "date format"),
    ("true", "TRUE", "true/false format"),
    ("a ", "a", "spacing"),
])
def test_harmless(before, after, kind):
    assert classify(before, after) == (kind, False)


@pytest.mark.parametrize("before, after", [
    ("120.00", "115"), ("00123", "124"), ("Desk", "Standing desk"), ("3-4", "10-Dec"),
    ("MARCH1", "2-Sep"), ("2026-01-05", "2026-01-06"), ("", "x"), ("x", ""), ("What?", "Why?"),
    ("8412345678901234567", "9.1E+18"), ("1234567890123456789", "1234567890123490000"),
])
def test_real_edits(before, after):
    assert classify(before, after) == ("edited", False)


def test_unscramble_leaves_good_text_alone():
    for text in ("Café", "Łódź", "naïve", "日本語", "Ã", "plain"):
        assert unscramble(text) is None
    for text in ("Café", "Àà", "“quoted”", "日本語"):
        broken = "".join(bytes([b]).decode("cp1252", "ignore") or chr(b) for b in text.encode())
        assert unscramble(broken) == text


def test_absurd_numbers_do_not_crash():
    for a in ("1E+999999999", "9" * 5000, "-1E-999999999", "Infinity", "NaN"):
        for b in ("5", "8.4E+18", "1E+999", a + "0"):
            classify(a, b)
            classify(b, a)
