from datetime import date

from settlement.periods import month_period, settlement_period


def test_first_fortnight():
    assert settlement_period(date(2026, 3, 10)) == (date(2026, 3, 1), date(2026, 3, 15))


def test_second_fortnight():
    assert settlement_period(date(2026, 3, 20)) == (
        date(2026, 3, 16),
        date(2026, 3, 31),
    )


def test_february_non_leap_year():
    assert settlement_period(date(2025, 2, 20)) == (
        date(2025, 2, 16),
        date(2025, 2, 28),
    )


def test_february_leap_year():
    assert settlement_period(date(2024, 2, 20)) == (
        date(2024, 2, 16),
        date(2024, 2, 29),
    )


def test_last_day_of_month():
    assert settlement_period(date(2026, 4, 30)) == (
        date(2026, 4, 16),
        date(2026, 4, 30),
    )


def test_december_last_day():
    assert settlement_period(date(2026, 12, 31)) == (
        date(2026, 12, 16),
        date(2026, 12, 31),
    )


def test_day_15_belongs_to_first_fortnight():
    assert settlement_period(date(2026, 3, 15)) == (
        date(2026, 3, 1),
        date(2026, 3, 15),
    )


def test_day_16_belongs_to_second_fortnight():
    assert settlement_period(date(2026, 3, 16)) == (
        date(2026, 3, 16),
        date(2026, 3, 31),
    )


def test_month_goes_from_the_first_to_the_last_day():
    assert month_period(date(2026, 4, 1)) == (date(2026, 4, 1), date(2026, 4, 30))
    assert month_period(date(2026, 4, 30)) == (date(2026, 4, 1), date(2026, 4, 30))


def test_month_period_in_a_leap_february():
    assert month_period(date(2024, 2, 20)) == (date(2024, 2, 1), date(2024, 2, 29))
