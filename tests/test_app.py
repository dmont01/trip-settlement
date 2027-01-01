import shutil
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from web import app as web_app
from web.source import SourceError

client = TestClient(web_app.app)


@pytest.fixture(autouse=True)
def restore_data():
    """Updating replaces the data in memory, so put it back after each test."""
    before = web_app.periods
    yield
    web_app.periods = before


def test_page_loads():
    assert client.get("/").status_code == 200


def test_summary_matches_the_trip_detail():
    for period in client.get("/api/periods").json():
        base = f"/api/periods/{period['start']}"
        body = client.get(f"{base}/summary").json()
        summary = body["totals"]
        trips = client.get(f"{base}/trips").json()
        complete = [trip for trip in trips if not trip["pending"]]
        assert summary["trips"] == len(complete)
        assert summary["pending"] == len(trips) - len(complete)
        lunches = body["costs"]["lunches"]
        assert summary["net"] == sum(trip["net"] for trip in complete) - lunches


def test_period_without_trips_returns_404():
    assert client.get("/api/periods/2020-01-01/summary").status_code == 404


def test_invalid_date_is_rejected():
    assert client.get("/api/periods/not-a-date/summary").status_code == 422


def test_special_trips_show_their_pay_and_the_usual_rate():
    trips = [
        trip
        for period in client.get("/api/periods").json()
        for trip in client.get(f"/api/periods/{period['start']}/trips").json()
    ]
    special = [trip for trip in trips if trip["special"]]
    assert special
    assert all(trip["driver_pay"] != trip["rate"] for trip in special)


def test_update_loads_the_new_trips():
    before = client.get("/api/periods").json()
    result = client.post("/api/update").json()
    after = client.get("/api/periods").json()
    assert result["added"] > 0
    assert result["trips"] == sum(period["trips"] + period["pending"] for period in after)
    assert len(after) > len(before)


def test_a_wrong_sheet_keeps_the_previous_data(monkeypatch):
    before = client.get("/api/periods").json()
    bad = replace(web_app.source, read_rows=lambda: [["not", "a", "trip", "sheet"]])
    monkeypatch.setattr(web_app, "source", bad)
    response = client.post("/api/update")
    assert response.status_code == 422
    assert response.json()["detail"]
    assert client.get("/api/periods").json() == before


def test_nothing_is_updated_by_just_opening_the_page():
    before = client.get("/api/periods").json()
    client.get("/")
    assert client.get("/api/update").status_code in (404, 405)
    assert client.get("/api/periods").json() == before


def test_a_connection_problem_keeps_the_previous_data(monkeypatch):
    def fail():
        raise SourceError("sin conexión")

    before = client.get("/api/periods").json()
    monkeypatch.setattr(web_app, "source", replace(web_app.source, read_rows=fail))
    response = client.post("/api/update")
    assert (response.status_code, response.json()["detail"]) == (502, ["sin conexión"])
    assert client.get("/api/periods").json() == before


def test_private_data_is_saved_and_survives_a_restart(monkeypatch, tmp_path):
    shutil.copy(web_app.source.folder / "rates.csv", tmp_path)
    private = replace(web_app.source, demo=False, folder=tmp_path)
    monkeypatch.setattr(web_app, "source", private)
    assert web_app.load_periods(private) == {}  # nothing has been read yet
    client.post("/api/update")
    assert web_app.load_periods(private) == web_app.periods


def test_updating_the_demo_does_not_change_its_files():
    files = {path: path.read_bytes() for path in web_app.source.folder.iterdir()}
    client.post("/api/update")
    assert files == {path: path.read_bytes() for path in web_app.source.folder.iterdir()}


def test_the_page_can_tell_demo_from_private_data(monkeypatch):
    assert client.get("/api/source").json() == {"demo": True}
    monkeypatch.setattr(web_app, "source", replace(web_app.source, demo=False))
    assert client.get("/api/source").json() == {"demo": False}


def test_each_month_is_the_sum_of_its_fortnights():
    fortnights = client.get("/api/periods").json()
    months = client.get("/api/periods?by=month").json()
    assert len(months) < len(fortnights)
    for month in months:
        parts = [part for part in fortnights if part["start"][:7] == month["start"][:7]]
        for key in ("trips", "pending", "gross", "costs", "net"):
            assert month[key] == sum(part[key] for part in parts)


def test_month_detail_matches_its_summary():
    [last] = client.get("/api/periods?by=month").json()[-1:]
    base = f"/api/periods/{last['start']}"
    totals = client.get(f"{base}/summary?by=month").json()["totals"]
    trips = client.get(f"{base}/trips?by=month").json()
    assert totals == {key: last[key] for key in totals}
    assert len(trips) == totals["trips"] + totals["pending"]


def test_an_unknown_grouping_is_rejected():
    assert client.get("/api/periods?by=week").status_code == 422


@pytest.mark.parametrize("by", ["fortnight", "month"])
def test_summary_compares_with_the_previous_period(by):
    first, second = client.get(f"/api/periods?by={by}").json()[:2]
    changes = client.get(f"/api/periods/{first['start']}/summary?by={by}").json()["changes"]
    assert set(changes.values()) == {None}
    body = client.get(f"/api/periods/{second['start']}/summary?by={by}").json()
    assert body["changes"]["gross"] == round((second["gross"] / first["gross"] - 1) * 100)
    assert body["margin"] == round(second["net"] / second["gross"] * 100)
