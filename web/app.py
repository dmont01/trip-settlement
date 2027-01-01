"""Web layer: turns HTTP requests into calls to the settlement package."""

import os
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles

from settlement.periods import month_period, settlement_period
from settlement.summary import (
    SettledTrip,
    changes,
    cost_breakdown,
    group_by_period,
    margin_percent,
    rank_by,
    settle,
    totals,
)
from settlement.sheet import SheetError, read_sheet
from settlement.trips import Trip, load_rates, load_trips, save_trips
from web.source import Source, SourceError, load_source

ROOT = Path(__file__).resolve().parent.parent

app = FastAPI(title="Trip Settlement Dashboard")

# The demo is the default. Private data must be asked for: TRIP_DATA=private
source = load_source(os.environ.get("TRIP_DATA", "demo"))
if not source.demo:
    # There is no login, so real data is only served to this computer.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


def _periods_from(trips: list[Trip], origin: Source) -> dict[date, list[SettledTrip]]:
    return group_by_period(settle(trips, load_rates(origin.folder / "rates.csv")))


def load_periods(origin: Source) -> dict[date, list[SettledTrip]]:
    path = origin.folder / "trips.csv"
    if not origin.demo and not path.exists():
        return {}  # the private sheet has not been read yet
    return _periods_from(load_trips(path), origin)


# Loaded at startup: invalid data stops the app instead of showing wrong totals.
# After that, only the update button replaces it.
periods = load_periods(source)


Grouping = Literal["fortnight", "month"]


def _grouped(by: Grouping) -> dict[date, list[SettledTrip]]:
    if by == "fortnight":
        return periods
    return group_by_period((item for items in periods.values() for item in items), month_period)


def _trips_in(start: date, by: Grouping) -> list[SettledTrip]:
    groups = _grouped(by)
    if start not in groups:
        raise HTTPException(status_code=404, detail=f"No trips for period {start}")
    return groups[start]


@app.get("/api/source")
def data_source() -> dict:
    return {"demo": source.demo}


@app.get("/api/periods")
def list_periods(by: Grouping = "fortnight") -> list[dict]:
    """Totals per fortnight or month, oldest first. Feeds the selector and the trend."""
    period = month_period if by == "month" else settlement_period
    return [
        {"start": start, "end": period(start)[1], **totals(items, source.lunch_per_day)}
        for start, items in _grouped(by).items()
    ]


@app.post("/api/update")
def update() -> dict:
    """Read the sheet again. If anything is wrong, the previous data stays."""
    global periods
    try:
        trips = read_sheet(source.read_rows())
        updated = _periods_from(trips, source)
    except SourceError as error:
        raise HTTPException(status_code=502, detail=[str(error)]) from error
    except SheetError as error:
        raise HTTPException(status_code=422, detail=error.problems) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=[str(error)]) from error
    known = {item.trip.trip_id for items in periods.values() for item in items}
    if not source.demo:
        save_trips(source.folder / "trips.csv", trips)
    periods = updated
    return {
        "trips": len(trips),
        "added": sum(trip.trip_id not in known for trip in trips),
        "pending": sum(trip.pending for trip in trips),
    }


@app.get("/api/periods/{start}/summary")
def period_summary(start: date, by: Grouping = "fortnight") -> dict:
    items = _trips_in(start, by)
    now = totals(items, source.lunch_per_day)
    groups = _grouped(by)
    earlier = [day for day in groups if day < start]
    before = totals(groups[max(earlier)], source.lunch_per_day) if earlier else None
    return {
        "totals": now,
        "margin": margin_percent(now),
        "changes": changes(now, before),
        "costs": cost_breakdown(items, source.lunch_per_day),
        "vehicles": rank_by(items, lambda i: i.trip.plate, lambda i: i.net),
        "clients": rank_by(items, lambda i: i.trip.client, lambda i: i.net),
        "drivers": rank_by(items, lambda i: i.trip.driver_name, lambda i: i.driver_pay),
    }


@app.get("/api/periods/{start}/trips")
def period_trips(start: date, by: Grouping = "fortnight") -> list[dict]:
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
            "pending": item.trip.pending,
            "special": item.special,
            "driver_pay": item.driver_pay,
            "rate": item.rate,
        }
        for item in _trips_in(start, by)
    ]


# Mounted last so it does not shadow the /api routes.
app.mount("/", StaticFiles(directory=ROOT / "web" / "static", html=True), name="static")
