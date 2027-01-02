import os
from dataclasses import replace
from datetime import date, datetime

from fastapi.testclient import TestClient

from settlement.day import day_report, day_to_show
from settlement.fuel import DayMileage
from settlement.rates import DriverRate
from settlement.summary import settle
from settlement.tolls import Toll
from settlement.trips import Trip
from web import app as web_app
from web import gps

DAY = date(2026, 12, 31)
client = TestClient(web_app.app)


def trips(*rows):
    """Each row: day, plate, tolls, number of tolls."""
    return settle(
        [Trip(f"T{n}", day, plate, "Ana", "Ana", "C", "O", "D", 100_000, 0, tolls, 0, toll_count=count)
         for n, (day, plate, tolls, count) in enumerate(rows)],
        [DriverRate("*", 1, date(2026, 1, 1))])


def toll(plate, amount, day=DAY):
    return Toll("k", "P1", day, plate, "NORTE", "B2", amount)


def on(*days):
    return trips(*[(date(2026, 12, day), "AAA111", 0, 0) for day in days])


def test_yesterday_comes_first_even_if_today_already_has_trips():
    assert day_to_show(on(28, 30, 31), today=date(2026, 12, 31)) == date(2026, 12, 30)


def test_without_trips_yesterday_the_last_day_loaded_is_shown():
    assert day_to_show(on(20, 28), today=date(2026, 12, 31)) == date(2026, 12, 28)
    assert day_to_show(on(28, 31), today=date(2026, 12, 31)) == date(2026, 12, 31)


def test_a_future_date_or_no_trips_never_count():
    assert day_to_show(on(31), today=date(2026, 12, 15)) is None
    assert day_to_show([], today=DAY) is None


def test_written_and_billed_tolls_stay_in_their_own_columns():
    items = trips((DAY, "AAA111", 30_000, 2), (DAY, "AAA111", 10_000, 1), (DAY, "BBB222", 20_000, 1),
                  (date(2026, 12, 30), "AAA111", 99_000, 9))
    bills = [toll("AAA111", 15_000), toll("AAA111", 15_000), toll("AAA111", 12_000), toll("AAA111", 77_000, date(2026, 12, 30))]
    report = day_report(items, bills, [], DAY)
    first, second = report["vehicles"]
    assert first == {"plate": "AAA111", "trips": 2, "km": None, "noted": 40_000, "noted_passes": 3,
                     "billed": 42_000, "passes": 3, "state": "compared"}
    assert (second["noted"], second["billed"], second["state"]) == (20_000, 0, "no_invoices")
    assert (report["trips"], report["noted"], report["billed"]) == (3, 60_000, 42_000)


def test_kilometers_without_data_are_unknown_and_not_zero():
    items = trips((DAY, "AAA111", 0, 0), (DAY, "BBB222", 0, 0))
    nothing = day_report(items, [], [], DAY)
    assert (nothing["km"], nothing["km_missing"]) == (None, 2)
    some = day_report(items, [], [DayMileage(DAY, "AAA111", 120_400), DayMileage(date(2026, 12, 30), "BBB222", 9_000)], DAY)
    assert (some["km"], some["km_missing"]) == (120, 1)


def test_a_vehicle_that_moved_or_paid_tolls_without_trips_is_not_hidden():
    moved = [DayMileage(DAY, "CCC333", 50_000), DayMileage(DAY, "DDD444", 0)]
    report = day_report(trips((DAY, "AAA111", 0, 0)), [toll("BBB222", 9_000)], moved, DAY)
    assert [(row["plate"], row["trips"], row["state"]) for row in report["vehicles"]] == [
        ("AAA111", 1, "none"), ("BBB222", 0, "no_trip"), ("CCC333", 0, "none")]


def test_a_pending_trip_has_unknown_tolls_and_not_zero():
    report = day_report(trips((DAY, "AAA111", None, None)), [], [], DAY)
    assert (report["trips"], report["pending"], report["noted"]) == (1, 1, None)
    report = day_report(trips((DAY, "AAA111", None, None), (DAY, "BBB222", 9_000, 1)), [], [], DAY)
    assert (report["noted"], [row["noted"] for row in report["vehicles"]]) == (9_000, [None, 9_000])


def test_the_demo_shows_its_last_day(monkeypatch):
    answer = client.get("/api/day").json()
    last = max(item.trip.trip_date for item in web_app._all_trips())
    assert (answer["report"]["day"], answer["yesterday"], answer["updated_at"]) == (last.isoformat(), False, None)
    monkeypatch.setattr(web_app, "_today", lambda: date.fromordinal(last.toordinal() + 1))
    assert client.get("/api/day").json()["yesterday"] is True
    monkeypatch.setattr(web_app, "periods", {})
    assert client.get("/api/day").json()["report"] is None


def test_it_says_when_the_sheet_was_last_read(monkeypatch, tmp_path):
    monkeypatch.setattr(web_app, "source", replace(web_app.source, demo=False, folder=tmp_path))
    assert client.get("/api/day").json()["updated_at"] is None
    (tmp_path / "trips.csv").write_text("")
    moment = datetime(2027, 1, 1, 15, 3, tzinfo=gps.COLOMBIA).timestamp()
    os.utime(tmp_path / "trips.csv", (moment, moment))
    assert client.get("/api/day").json()["updated_at"] == "2027-01-01T15:03:00"
