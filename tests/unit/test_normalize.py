from decimal import Decimal

import pytest

from linguabit.career.normalize import parse_date, parse_number


@pytest.mark.parametrize(
    ("raw", "value", "ambiguous"),
    [
        ("1.500", Decimal(1500), False),
        ("1,5", Decimal("1.5"), False),
        ("1,500", None, True),
        ("1.5", None, True),
        ("R$ 1.500,00", Decimal("1500.00"), False),
        ("Bs. 300", Decimal(300), False),
        ("٣٠٠", Decimal(300), False),
    ],
)
def test_numbers(raw: str, value: Decimal | None, ambiguous: bool) -> None:
    n = parse_number(raw)
    assert n.value == value
    assert n.ambiguous is ambiguous


def test_currency_is_kept_never_converted() -> None:
    assert parse_number("Bs. 300").currency == "VES"
    assert parse_number("R$ 1.500,00").currency == "BRL"


def test_approximate_is_marked() -> None:
    n = parse_number("uns 20")
    assert n.approximate and n.value == Decimal(20)


def test_arabic_indic_digits_are_marked_normalized() -> None:
    assert parse_number("٣٠٠").normalized


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("03/04/2021", (2021, 4, 3)),
        ("13/04/2021", (2021, 4, 13)),
        ("2019", (2019, None, None)),
    ],
)
def test_dates(raw: str, expected: tuple[int, int | None, int | None]) -> None:
    d = parse_date(raw)
    assert (d.year, d.month, d.day) == expected
    assert not d.ambiguous


def test_us_format_date_is_a_question() -> None:
    assert parse_date("04/13/2021").ambiguous


def test_open_ended_period() -> None:
    assert parse_date("até hoje").open_ended
