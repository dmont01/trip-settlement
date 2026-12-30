"""Load and validate trips and driver rates from CSV files."""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from settlement.rates import DriverRate


@dataclass(frozen=True)
class Trip:
    """One trip. All amounts are whole Colombian pesos."""

    trip_id: str
    trip_date: date
    plate: str
    driver_id: str
    driver_name: str
    client: str
    origin: str
    destination: str
    gross: int
    fuel: int
    tolls: int
    loading: int


def _amount(value: str) -> int:
    amount = int(value)
    if amount < 0:
        raise ValueError(f"negative amount {amount}")
    return amount


def load_trips(path: Path) -> list[Trip]:
    """Read trips, failing with the row number if any row is invalid."""
    trips = []
    seen_ids = set()
    with path.open(encoding="utf-8", newline="") as file:
        for line, row in enumerate(csv.DictReader(file), start=2):
            try:
                trip = Trip(
                    trip_id=row["trip_id"],
                    trip_date=date.fromisoformat(row["trip_date"]),
                    plate=row["plate"],
                    driver_id=row["driver_id"],
                    driver_name=row["driver_name"],
                    client=row["client"],
                    origin=row["origin"],
                    destination=row["destination"],
                    gross=_amount(row["gross"]),
                    fuel=_amount(row["fuel"]),
                    tolls=_amount(row["tolls"]),
                    loading=_amount(row["loading"]),
                )
                if trip.trip_id in seen_ids:
                    raise ValueError(f"duplicate trip id {trip.trip_id}")
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{path.name}, line {line}: {error}") from error
            seen_ids.add(trip.trip_id)
            trips.append(trip)
    return trips


def load_rates(path: Path) -> list[DriverRate]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            DriverRate(
                driver_id=row["driver_id"],
                amount=_amount(row["amount"]),
                valid_from=date.fromisoformat(row["valid_from"]),
            )
            for row in csv.DictReader(file)
        ]
