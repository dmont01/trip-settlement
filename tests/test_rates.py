
from datetime import date

import pytest

from settlement.rates import DriverRate, rate_for


@pytest.fixture
def rates():
    return [
        DriverRate("DRV-001", 50000, date(2026, 1, 1)),
        DriverRate("DRV-001", 60000, date(2026, 3, 1)),
        DriverRate("DRV-002", 70000, date(2026, 1, 1)),
    ]


def test_rate_before_change(rates):
    assert rate_for(
        rates, "DRV-001", date(2026, 2, 15)
    ) == 50000


def test_rate_on_effective_date(rates):
    assert rate_for(
        rates, "DRV-001", date(2026, 3, 1)
    ) == 60000


def test_unsorted_rates():
    rates = [
        DriverRate("DRV-001", 60000, date(2026, 3, 1)),
        DriverRate("DRV-001", 50000, date(2026, 1, 1)),
    ]

    assert rate_for(
        rates, "DRV-001", date(2026, 2, 15)
    ) == 50000


def test_trip_before_first_rate():
    rates = [
        DriverRate("DRV-001", 50000, date(2026, 3, 1)),
    ]

    with pytest.raises(ValueError):
        rate_for(rates, "DRV-001", date(2026, 2, 28))


def test_unknown_driver():
    rates = [
        DriverRate("DRV-001", 50000, date(2026, 1, 1)),
    ]

    with pytest.raises(ValueError):
        rate_for(rates, "DRV-999", date(2026, 2, 1))


def test_duplicate_effective_dates():
    rates = [
        DriverRate("DRV-001", 50000, date(2026, 1, 1)),
        DriverRate("DRV-001", 60000, date(2026, 1, 1)),
    ]

    with pytest.raises(ValueError):
        rate_for(rates, "DRV-001", date(2026, 1, 15))
