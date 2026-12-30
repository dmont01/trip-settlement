from datetime import date

from settlement.periods import settlement_period


def test_first_fortnight():
    assert settlement_period(date(2026, 3, 10)) == (date(2026, 3, 1), date(2026, 3, 15))

#Mis pruebas de la funcion settlement_period, para verificar que devuelve el primer y ultimo dia del mes correctamente.

from datetime import date

from settlement.periods import settlement_period


def test_first_fortnight():
    assert settlement_period(date(2026, 3, 10)) == (
        date(2026, 3, 1),
        date(2026, 3, 15),
    )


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
#Pruebas Adicionnales
def test_april_last_day():
    assert settlement_period(date(2026, 4, 30)) == (
        date(2026, 4, 16),
        date(2026, 4, 30),
    )


def test_december_last_day():
    assert settlement_period(date(2026, 12, 31)) == (
        date(2026, 12, 16),
        date(2026, 12, 31),
    )

#Pruebas de las fronteras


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
