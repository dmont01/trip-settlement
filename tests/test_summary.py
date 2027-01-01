from datetime import date

import pytest

from settlement.periods import month_period
from settlement.rates import DriverRate
from settlement.summary import (
    change_percent,
    changes,
    cost_breakdown,
    group_by_period,
    margin_percent,
    rank_by,
    settle,
    totals,
)
from settlement.trips import Trip

RATES = [
    DriverRate("DRV-001", 50_000, date(2026, 1, 1)),
    DriverRate("DRV-001", 60_000, date(2026, 3, 1)),
]
LUNCH = 15_000  # per driver and worked day


def make_trip(
    trip_id="T-1", day=date(2026, 2, 10), plate="DEMO-01", gross=500_000, driver_pay=None,
    driver_id="DRV-001",
):
    return Trip(
        trip_id, day, plate, driver_id, "Demo Driver", "Client", "A", "B",
        gross=gross, fuel=100_000, tolls=36_000, loading=20_000, driver_pay=driver_pay,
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
    assert sum(cost_breakdown(items, LUNCH).values()) == totals(items, LUNCH)["costs"]


def test_a_losing_trip_has_negative_net():
    assert totals(settle([make_trip(gross=100_000)], RATES), LUNCH)["net"] == -121_000  # 100,000 - 206,000 - 15,000


def test_rank_by_puts_highest_first():
    items = settle([make_trip(), make_trip("T-2", plate="DEMO-02", gross=900_000)], RATES)
    ranking = rank_by(items, lambda i: i.trip.plate, lambda i: i.net)
    assert [row["name"] for row in ranking] == ["DEMO-02", "DEMO-01"]


def test_recorded_pay_wins_over_the_rate():
    [item] = settle([make_trip(driver_pay=90_000)], RATES)
    assert item.driver_pay == 90_000
    assert item.net == 254_000  # 500,000 - 156,000 - 90,000


def test_recorded_pay_of_zero_is_respected():
    [item] = settle([make_trip(driver_pay=0)], RATES)
    assert item.driver_pay == 0


def test_a_pending_trip_is_counted_but_never_added_up():
    complete = settle([make_trip()], RATES)
    both = settle([make_trip(), make_trip("T-2", gross=None)], RATES)
    assert both[1].net is None
    assert totals(both, LUNCH) == {**totals(complete, LUNCH), "pending": 1}
    assert cost_breakdown(both, LUNCH) == cost_breakdown(complete, LUNCH)
    by_plate = (lambda i: i.trip.plate, lambda i: i.net)
    assert rank_by(both, *by_plate) == rank_by(complete, *by_plate)


def test_a_period_with_only_pending_trips_still_appears():
    items = settle([make_trip(gross=None)], RATES)
    assert list(group_by_period(items)) == [date(2026, 2, 1)]
    assert totals(items, LUNCH) == {"trips": 0, "pending": 1, "gross": 0, "costs": 0, "net": 0}


def test_lunch_is_paid_once_per_driver_and_day():
    rates = [*RATES, DriverRate("DRV-002", 50_000, date(2026, 1, 1))]
    items = settle(
        [
            make_trip("T-1"),
            make_trip("T-2"),  # same driver, same day: no second lunch
            make_trip("T-3", day=date(2026, 2, 11)),
            make_trip("T-4", driver_id="DRV-002"),
        ],
        rates,
    )
    assert cost_breakdown(items, LUNCH)["lunches"] == 45_000


def test_net_total_is_trip_results_minus_lunches():
    items = settle([make_trip(), make_trip("T-2")], RATES)
    assert totals(items, LUNCH)["net"] == 2 * 294_000 - 15_000


@pytest.mark.parametrize(
    "driver_pay, special",
    [(None, False), (50_000, False), (90_000, True), (35_000, True)],
)
def test_a_trip_is_special_when_its_pay_differs_from_the_rate(driver_pay, special):
    [item] = settle([make_trip(driver_pay=driver_pay)], RATES)
    assert item.special is special
    assert item.rate == 50_000


def test_a_month_joins_its_two_fortnights_but_not_another_month():
    items = settle(
        [
            make_trip("T-1", date(2026, 2, 15)),
            make_trip("T-2", date(2026, 2, 16)),
            make_trip("T-3", date(2026, 3, 1)),
        ],
        RATES,
    )
    groups = group_by_period(items, month_period)
    assert [len(trips) for trips in groups.values()] == [2, 1]
    assert list(groups) == [date(2026, 2, 1), date(2026, 3, 1)]


@pytest.mark.parametrize(
    "net, gross, expected",
    [(294, 500, 59), (1, 3, 33), (125, 1000, 13), (-106, 100, -106), (-50, 0, 0)],
)
def test_margin_is_a_whole_percentage_of_the_income(net, gross, expected):
    assert margin_percent({"net": net, "gross": gross}) == expected


@pytest.mark.parametrize(
    "now, before, expected",
    [
        (150, 100, 50),
        (50, 100, -50),
        (100, 100, 0),
        (50, -100, 150),  # from a loss to a gain is an improvement
        (-200, -100, -100),
        (10, 0, None),  # nothing to compare with
    ],
)
def test_change_against_the_previous_period(now, before, expected):
    assert change_percent(now, before) == expected


def test_changes_without_a_previous_period_are_empty():
    now = {"net": 1, "gross": 2, "costs": 1, "trips": 1, "pending": 0}
    assert changes(now, None) == {"net": None, "gross": None, "costs": None, "trips": None}
    assert changes(now, now) == {"net": 0, "gross": 0, "costs": 0, "trips": 0}
