from datetime import date

import pytest

from settlement.rates import DriverRate
from settlement.summary import cost_breakdown, group_by_period, rank_by, settle, totals
from settlement.trips import Trip

RATES = [
    DriverRate("DRV-001", 50_000, date(2026, 1, 1)),
    DriverRate("DRV-001", 60_000, date(2026, 3, 1)),
]


def make_trip(trip_id="T-1", day=date(2026, 2, 10), plate="DEMO-01", gross=500_000):
    return Trip(
        trip_id, day, plate, "DRV-001", "Demo Driver", "Client", "A", "B",
        gross=gross, fuel=100_000, tolls=36_000, loading=20_000,
    )


def test_net_subtracts_every_cost():
    [item] = settle([make_trip()], RATES)
    assert item.costs == 206_000  # 100,000 + 36,000 + 20,000 + 50,000
    assert item.net == 294_000


def test_each_trip_uses_the_rate_of_its_own_date():
    items = settle([make_trip(), make_trip("T-2", date(2026, 3, 1))], RATES)
    assert [item.driver_pay for item in items] == [50_000, 60_000]


def test_trip_without_a_rate_is_an_error():
    with pytest.raises(ValueError):
        settle([make_trip(day=date(2025, 12, 31))], RATES)


def test_periods_split_between_day_15_and_16_and_are_sorted():
    items = settle(
        [make_trip("T-2", date(2026, 2, 16)), make_trip("T-1", date(2026, 2, 15))], RATES
    )
    groups = group_by_period(items)
    assert list(groups) == [date(2026, 2, 1), date(2026, 2, 16)]


def test_cost_breakdown_adds_up_to_total_costs():
    items = settle([make_trip(), make_trip("T-2")], RATES)
    assert sum(cost_breakdown(items).values()) == totals(items)["costs"]


def test_a_losing_trip_has_negative_net():
    assert totals(settle([make_trip(gross=100_000)], RATES))["net"] == -106_000


def test_rank_by_puts_highest_first():
    items = settle([make_trip(), make_trip("T-2", plate="DEMO-02", gross=900_000)], RATES)
    ranking = rank_by(items, lambda i: i.trip.plate, lambda i: i.net)
    assert [row["name"] for row in ranking] == ["DEMO-02", "DEMO-01"]
