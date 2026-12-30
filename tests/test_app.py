from fastapi.testclient import TestClient

from web.app import app

client = TestClient(app)


def test_page_loads():
    assert client.get("/").status_code == 200


def test_summary_matches_the_trip_detail():
    for period in client.get("/api/periods").json():
        base = f"/api/periods/{period['start']}"
        summary = client.get(f"{base}/summary").json()["totals"]
        trips = client.get(f"{base}/trips").json()
        assert summary["trips"] == len(trips)
        assert summary["net"] == sum(trip["net"] for trip in trips)


def test_period_without_trips_returns_404():
    assert client.get("/api/periods/2020-01-01/summary").status_code == 404


def test_invalid_date_is_rejected():
    assert client.get("/api/periods/not-a-date/summary").status_code == 422
