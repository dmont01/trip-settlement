"""Web layer: turns HTTP requests into calls to the settlement package."""

from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from settlement.periods import settlement_period
from settlement.summary import (
    SettledTrip,
    cost_breakdown,
    group_by_period,
    rank_by,
    settle,
    totals,
)
from settlement.trips import load_rates, load_trips

ROOT = Path(__file__).resolve().parent.parent
DEMO_DATA = ROOT / "data" / "demo"

app = FastAPI(title="Trip Settlement Dashboard")

# Loaded once at startup: invalid data stops the app instead of showing wrong totals.
PERIODS = group_by_period(
    settle(
        load_trips(DEMO_DATA / "trips.csv"),
        load_rates(DEMO_DATA / "rates.csv"),
    )
)


def _trips_in(start: date) -> list[SettledTrip]:
    if start not in PERIODS:
        raise HTTPException(status_code=404, detail=f"No trips for period {start}")
    return PERIODS[start]


@app.get("/api/periods")
def list_periods() -> list[dict]:
    """Totals per fortnight, oldest first. Feeds the selector and the trend."""
    return [
        {"start": start, "end": settlement_period(start)[1], **totals(items)}
        for start, items in PERIODS.items()
    ]


@app.get("/api/periods/{start}/summary")
def period_summary(start: date) -> dict:
    items = _trips_in(start)
    return {
        "totals": totals(items),
        "costs": cost_breakdown(items),
        "vehicles": rank_by(items, lambda i: i.trip.plate, lambda i: i.net),
        "clients": rank_by(items, lambda i: i.trip.client, lambda i: i.net),
        "drivers": rank_by(items, lambda i: i.trip.driver_name, lambda i: i.driver_pay),
    }


@app.get("/api/periods/{start}/trips")
def period_trips(start: date) -> list[dict]:
    return [
        {
            "id": item.trip.trip_id,
            "date": item.trip.trip_date,
            "plate": item.trip.plate,
            "driver": item.trip.driver_name,
            "client": item.trip.client,
            "route": f"{item.trip.origin} → {item.trip.destination}",
            "gross": item.trip.gross,
            "costs": item.costs,
            "net": item.net,
        }
        for item in _trips_in(start)
    ]


# Mounted last so it does not shadow the /api routes.
app.mount("/", StaticFiles(directory=ROOT / "web" / "static", html=True), name="static")
