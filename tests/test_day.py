import os
from dataclasses import replace
from datetime import date, datetime

from fastapi.testclient import TestClient

from settlement.day import day_reports, day_to_show
from settlement.fuel import DayMileage, Fill
from settlement.invoices import Invoice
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


def day_report(items, tolls=(), mileage=(), day=DAY, fills=(), invoices=(), **filters):
    [report] = day_reports(items, tolls, mileage, fills, invoices, day, day, **filters)
    return report


def fill(plate, amount, gallons, day=DAY):
    return Fill(day, plate, gallons, None, amount)


def bill(plate, amount, gallons, day=DAY):
    return Invoice(f"{plate}{amount}", "F1", day, "Demo", amount, "ACPM", plate, gallons)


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
    assert first == {"plate": "AAA111", "trips": 2, "pending": 0, "km": None, "fuel": None, "noted": 40_000, "noted_passes": 3,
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


def test_written_and_billed_fuel_are_compared():
    items = trips((DAY, "AAA111", 0, 0), (DAY, "BBB222", 0, 0), (DAY, "CCC333", 0, 0), (DAY, "DDD444", 0, 0))
    fills = [fill("AAA111", 100_000, 9_000), fill("AAA111", 50_000, 4_469), fill("BBB222", 80_000, 7_000), fill("CCC333", 1, 1)]
    bills = [bill("AAA111", 150_000, 13_469), bill("BBB222", 90_000, 8_000), bill("EEE555", 70_000, 6_000),
             bill("", 60_000, 5_000), bill("AAA111", 999, 0)]  # the last one is not fuel
    report = day_report(items, fills=fills, invoices=bills)
    fuel = {row["plate"]: row["fuel"] for row in report["vehicles"]}
    assert fuel["AAA111"] == {
        "noted": 150_000, "noted_gallons": 13.5, "billed": 150_000, "billed_gallons": 13.5, "state": "same"}
    assert [fuel[plate] and fuel[plate]["state"] for plate in ("BBB222", "CCC333", "DDD444", "EEE555")] == [
        "different", "no_invoice", None, "not_noted"]
    assert (fuel["CCC333"]["billed"], fuel["EEE555"]["noted"]) == (None, None)  # unknown, not zero
    assert (report["fuel_noted"], report["fuel_billed"], report["fuel_without_plate"]) == (230_001, 310_000, 1)


def test_days_come_newest_first_and_only_those_with_something():
    found = day_reports(on(1, 5, 9), [toll("AAA111", 1, date(2026, 12, 7))], [], [], [], date(2026, 12, 5), DAY)
    assert [report["day"].day for report in found] == [9, 7, 5]


def test_one_vehicle_can_be_chosen_and_the_totals_are_its_own():
    items = trips((DAY, "AAA111", 30_000, 2), (DAY, "BBB222", 20_000, 1))
    report = day_report(items, invoices=[bill("", 60_000, 5_000)], plate="BBB222")
    assert [row["plate"] for row in report["vehicles"]] == ["BBB222"]
    assert (report["trips"], report["noted"], report["fuel_without_plate"]) == (1, 20_000, 0)
    assert day_reports(items, [], [], [], [], DAY, DAY, plate="ZZZ999") == []


def test_only_the_tolls_that_do_not_match_can_be_chosen():
    items = trips((DAY, "AAA111", 30_000, 1), (DAY, "BBB222", 20_000, 1), (DAY, "CCC333", 0, 0),
                  (DAY, "DDD444", None, None), (DAY, "EEE555", 10_000, 1))
    report = day_report(items, [toll("AAA111", 30_000), toll("BBB222", 19_000)], mismatched=True)
    assert [row["plate"] for row in report["vehicles"]] == ["BBB222", "DDD444", "EEE555"]


def test_the_api_lists_the_days_of_the_demo():
    answer = client.get("/api/days?start=2026-12-01&end=2026-12-12&plate=DEMO-02").json()
    assert "DEMO-02" in answer["plates"]
    assert answer["days"] and {row["plate"] for day in answer["days"] for row in day["vehicles"]} == {"DEMO-02"}
    assert client.get("/api/days?start=x&end=2026-12-12").status_code == 422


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
