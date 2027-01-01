from datetime import date, timedelta

import pytest

from settlement.fleet import vehicle_results
from settlement.fuel import DayMileage, Fill, consumption, meters_between, read_fills
from settlement.table import SheetError

HEADER = ["Fecha", "Placa", "Galones", "Precio / Galón", "Valor Tanqueado", "Tanque Lleno"]


def fill(day, gallons, full=False, plate="A"):
    return Fill(date(2026, 11, day), plate, gallons, 11_000, gallons * 11, full)


def mileage(days, meters=100_000, plate="A"):
    return [DayMileage(date(2026, 11, 1) + timedelta(days=n), plate, meters) for n in range(days)]


def test_reads_gallons_as_thousandths():
    [item] = read_fills([HEADER, ["2026-11-09", "A", "8.969", "$11,149", "$100,000", "Sí"], ["2026-11-10"]])
    assert (item.gallons, item.full, item.doubtful) == (8_969, True, False)


def test_gallons_multiplied_by_a_thousand_are_rejected():
    with pytest.raises(SheetError, match="8,969.0"):
        read_fills([HEADER, ["2026-11-09", "A", "8,969.0", "$11,149", "$100,000"]])


def test_the_full_tank_column_is_optional():
    [item] = read_fills([HEADER[:5], ["2026-11-09", "A", "8.9", "", "$100,000"]])
    assert (item.gallons, item.full, item.doubtful) == (8_900, False, False)


def test_a_fill_that_does_not_match_its_price_is_doubtful():
    assert Fill(date(2026, 11, 12), "A", 9_066, 11_030, 150_000).doubtful


def test_consumption_between_full_tanks_ignores_the_first_fill():
    fills = [fill(1, 50_000, full=True), fill(3, 5_000), fill(7, 25_000, full=True), fill(9, 99_000)]
    used = consumption(fills, mileage(10), "A")
    assert used.exact
    assert (used.meters, used.gallons, used.km_per_gallon) == (600_000, 30_000, 20.0)


def test_without_full_tanks_it_is_an_estimate():
    used = consumption([fill(1, 10_000), fill(5, 20_000)], mileage(10), "A")
    assert (used.exact, used.km_per_gallon) == (False, 20.0)


def test_a_day_without_gps_data_gives_no_result_instead_of_a_low_one():
    used = consumption([fill(1, 10_000), fill(5, 20_000)], mileage(3), "A")
    assert (used.missing_days, used.km_per_gallon) == (1, None)


def test_weeks_without_fills_are_not_taken_as_low_consumption():
    later = Fill(date(2026, 12, 20), "A", 9_000, None, 99_000, False)
    used = consumption([fill(1, 10_000), fill(5, 20_000), later], mileage(60), "A")
    assert (used.end, used.km_per_gallon) == (date(2026, 11, 5), 20.0)
    assert consumption([fill(1, 10_000), later], mileage(60), "A") is None


def test_the_most_recent_stretch_is_used():
    fills = [fill(1, 10_000), fill(2, 10_000), fill(20, 10_000), fill(22, 20_000)]
    assert consumption(fills, mileage(30), "A").start == date(2026, 11, 20)


def test_one_fill_is_not_enough():
    assert consumption([fill(1, 10_000)], mileage(10), "A") is None


def test_unknown_distance_is_not_zero():
    days = mileage(2, meters=0)
    assert meters_between(days, "A", date(2026, 11, 1), date(2026, 11, 2)) == 0
    assert meters_between(days, "B", date(2026, 11, 1), date(2026, 11, 2)) is None


def test_a_vehicle_with_only_expenses_is_shown():
    from settlement.expenses import Expense
    day = date(2026, 11, 3)
    spent = [Expense(day, "B", "Seguro", "", "", 500, False, "")]
    [row] = vehicle_results([], spent, [], [], day, day)
    assert (row["plate"], row["after_expenses"], row["km"]) == ("B", -500, None)
