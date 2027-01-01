"""Load and validate trips and driver rates from CSV files."""

import csv
from collections.abc import Iterable
from dataclasses import astuple, dataclass, fields
from datetime import date
from pathlib import Path

from settlement.rates import DriverRate


@dataclass(frozen=True)
class Trip:
    """One trip. All amounts are whole Colombian pesos.

    None means "not known yet", which is different from zero.
    """

    trip_id: str
    trip_date: date
    plate: str
    driver_id: str
    driver_name: str
    client: str
    origin: str
    destination: str
    gross: int | None
    fuel: int | None
    tolls: int | None
    loading: int | None
    driver_pay: int | None = None  # pay recorded for this trip, if any
    pay_date: date | None = None  # day it is paid, if not in its own fortnight
    toll_count: int | None = None  # tolls written for the trip; only used to compare

    @property
    def pending(self) -> bool:
        """True while an amount is missing, so its result cannot be calculated."""
        return None in (self.gross, self.fuel, self.tolls, self.loading)


def _amount(value: str) -> int:
    amount = int(value)
    if amount < 0:
        raise ValueError(f"negative amount {amount}")
    return amount


def _optional_amount(value: str) -> int | None:
    return _amount(value) if value.strip() else None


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
                    gross=_optional_amount(row["gross"]),
                    fuel=_optional_amount(row["fuel"]),
                    tolls=_optional_amount(row["tolls"]),
                    loading=_optional_amount(row["loading"]),
                    driver_pay=_optional_amount(row.get("driver_pay", "")),
                    pay_date=date.fromisoformat(row["pay_date"]) if row.get("pay_date") else None,
                    toll_count=_optional_amount(row.get("toll_count") or ""),
                )
                if trip.trip_id in seen_ids:
                    raise ValueError(f"duplicate trip id {trip.trip_id}")
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{path.name}, line {line}: {error}") from error
            seen_ids.add(trip.trip_id)
            trips.append(trip)
    return trips


def save_trips(path: Path, trips: Iterable[Trip]) -> None:
    """Write trips so load_trips can read them. A failure keeps the old file."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(field.name for field in fields(Trip))
        writer.writerows(astuple(trip) for trip in trips)  # None becomes an empty cell
    temporary.replace(path)


def load_rates(path: Path) -> list[DriverRate]:
    """Read driver rates, failing with the line number if any row is invalid."""
    rates = []
    with path.open(encoding="utf-8", newline="") as file:
        for line, row in enumerate(csv.DictReader(file), start=2):
            try:
                rates.append(DriverRate(
                    driver_id=row["driver_id"],
                    amount=_amount(row["amount"]),
                    valid_from=date.fromisoformat(row["valid_from"]),
                ))
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{path.name}, line {line}: {error}") from error
    return rates
