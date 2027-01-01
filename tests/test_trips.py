from datetime import date

import pytest

from settlement.rates import DriverRate
from settlement.trips import load_rates, load_trips, save_trips

HEADER = "trip_id,trip_date,plate,driver_id,driver_name,client,origin,destination,gross,fuel,tolls,loading\n"
GOOD = "T-1,2026-02-10,DEMO-01,DRV-001,Demo,Client,A,B,500000,100000,0,0\n"


def write(tmp_path, *rows):
    path = tmp_path / "trips.csv"
    path.write_text(HEADER + "".join(rows), encoding="utf-8")
    return path


def test_loads_a_valid_trip(tmp_path):
    [trip] = load_trips(write(tmp_path, GOOD))
    assert trip.gross == 500_000


@pytest.mark.parametrize(
    "bad_row",
    [
        GOOD.replace("T-1", "T-2").replace("500000", "-1"),
        GOOD.replace("T-1", "T-2").replace("500000", "abc"),
        GOOD.replace("T-1", "T-2").replace("2026-02-10", "2026-02-30"),
        GOOD,  # duplicate id
    ],
)
def test_reports_the_line_of_an_invalid_trip(tmp_path, bad_row):
    with pytest.raises(ValueError, match="line 3"):
        load_trips(write(tmp_path, GOOD, bad_row))


def test_an_empty_amount_makes_the_trip_pending(tmp_path):
    [trip] = load_trips(write(tmp_path, GOOD.replace("500000", "")))
    assert trip.gross is None
    assert trip.pending


def test_zero_is_a_known_amount_not_a_pending_one(tmp_path):
    [trip] = load_trips(write(tmp_path, GOOD))
    assert trip.tolls == 0
    assert not trip.pending


@pytest.mark.parametrize("value, expected", [("90000", 90_000), ("", None)])
def test_reads_the_recorded_driver_pay(tmp_path, value, expected):
    path = tmp_path / "trips.csv"
    path.write_text(
        HEADER.strip() + ",driver_pay\n" + GOOD.strip() + f",{value}\n", encoding="utf-8"
    )
    [trip] = load_trips(path)
    assert trip.driver_pay == expected


def test_saved_trips_can_be_read_back(tmp_path):
    original = load_trips(write(tmp_path, GOOD, GOOD.replace("T-1", "T-2").replace("500000", "")))
    saved = tmp_path / "saved.csv"
    save_trips(saved, original)
    assert load_trips(saved) == original
    assert [path.name for path in tmp_path.iterdir()] == ["saved.csv", "trips.csv"]


def write_rates(tmp_path, *rows):
    path = tmp_path / "rates.csv"
    path.write_text("driver_id,amount,valid_from\n" + "\n".join(rows), encoding="utf-8")
    return path


def test_loads_driver_rates(tmp_path):
    rates = load_rates(write_rates(tmp_path, "*,50000,2026-01-01", "Demo,65000,2026-03-01"))
    assert rates == [
        DriverRate("*", 50_000, date(2026, 1, 1)),
        DriverRate("Demo", 65_000, date(2026, 3, 1)),
    ]


@pytest.mark.parametrize("bad", ["Demo,-1,2026-01-01", "Demo,65.5,2026-01-01", "Demo,65000,ayer", "Demo"])
def test_reports_the_line_of_an_invalid_rate(tmp_path, bad):
    with pytest.raises(ValueError, match="rates.csv, line 3"):
        load_rates(write_rates(tmp_path, "*,50000,2026-01-01", bad))
