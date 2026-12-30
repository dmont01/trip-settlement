"""Business calculations for the dashboard. No web or file access here."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date

from settlement.periods import settlement_period
from settlement.rates import DriverRate, rate_for
from settlement.trips import Trip


@dataclass(frozen=True)
class SettledTrip:
    """A trip together with the driver pay in force on its date."""

    trip: Trip
    driver_pay: int

    @property
    def costs(self) -> int:
        trip = self.trip
        return trip.fuel + trip.tolls + trip.loading + self.driver_pay

    @property
    def net(self) -> int:
        return self.trip.gross - self.costs


def settle(trips: Iterable[Trip], rates: list[DriverRate]) -> list[SettledTrip]:
    return [
        SettledTrip(trip, rate_for(rates, trip.driver_id, trip.trip_date))
        for trip in trips
    ]


def group_by_period(settled: Iterable[SettledTrip]) -> dict[date, list[SettledTrip]]:
    """Group trips by the first day of their fortnight, oldest first."""
    groups = defaultdict(list)
    for item in settled:
        start, _ = settlement_period(item.trip.trip_date)
        groups[start].append(item)
    return dict(sorted(groups.items()))


def totals(settled: Iterable[SettledTrip]) -> dict[str, int]:
    items = list(settled)
    return {
        "trips": len(items),
        "gross": sum(item.trip.gross for item in items),
        "costs": sum(item.costs for item in items),
        "net": sum(item.net for item in items),
    }


def cost_breakdown(settled: Iterable[SettledTrip]) -> dict[str, int]:
    items = list(settled)
    return {
        "fuel": sum(item.trip.fuel for item in items),
        "tolls": sum(item.trip.tolls for item in items),
        "loading": sum(item.trip.loading for item in items),
        "driver_pay": sum(item.driver_pay for item in items),
    }


def rank_by(
    settled: Iterable[SettledTrip],
    key: Callable[[SettledTrip], str],
    value: Callable[[SettledTrip], int],
) -> list[dict]:
    """Add up `value` per `key`, highest first."""
    groups = defaultdict(lambda: {"value": 0, "trips": 0})
    for item in settled:
        group = groups[key(item)]
        group["value"] += value(item)
        group["trips"] += 1
    rows = [{"name": name, **group} for name, group in groups.items()]
    return sorted(rows, key=lambda row: (-row["value"], row["name"]))
