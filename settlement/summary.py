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
    """A trip with its driver pay. Costs and net are None while it is pending."""

    trip: Trip
    driver_pay: int
    rate: int  # the driver's usual rate on that date

    @property
    def special(self) -> bool:
        """True when the trip was paid differently from the driver's rate."""
        return self.driver_pay != self.rate

    @property
    def costs(self) -> int | None:
        trip = self.trip
        if trip.pending:
            return None
        return trip.fuel + trip.tolls + trip.loading + self.driver_pay

    @property
    def net(self) -> int | None:
        if self.trip.pending:
            return None
        return self.trip.gross - self.costs


def settle(trips: Iterable[Trip], rates: list[DriverRate]) -> list[SettledTrip]:
    """Pay each trip what was recorded for it or, if nothing was, the rate."""
    settled = []
    for trip in trips:
        rate = rate_for(rates, trip.driver_id, trip.trip_date)
        pay = rate if trip.driver_pay is None else trip.driver_pay
        settled.append(SettledTrip(trip, pay, rate))
    return settled


def _complete(settled: Iterable[SettledTrip]) -> list[SettledTrip]:
    return [item for item in settled if not item.trip.pending]


def group_by_period(
    settled: Iterable[SettledTrip],
    period: Callable[[date], tuple[date, date]] = settlement_period,
) -> dict[date, list[SettledTrip]]:
    """Group trips by the first day of their period (a fortnight), oldest first."""
    groups = defaultdict(list)
    for item in settled:
        start, _ = period(item.trip.trip_date)
        groups[start].append(item)
    return dict(sorted(groups.items()))


def _lunches(items: list[SettledTrip], lunch_per_day: int) -> int:
    """One lunch per driver and day, no matter how many trips they made."""
    days = {(item.trip.driver_id, item.trip.trip_date) for item in items}
    return len(days) * lunch_per_day


def totals(settled: Iterable[SettledTrip], lunch_per_day: int) -> dict[str, int]:
    """Add up complete trips and their lunches. Pending trips are only counted."""
    everything = list(settled)
    items = _complete(everything)
    lunches = _lunches(items, lunch_per_day)
    return {
        "trips": len(items),
        "pending": len(everything) - len(items),
        "gross": sum(item.trip.gross for item in items),
        "costs": sum(item.costs for item in items) + lunches,
        "net": sum(item.net for item in items) - lunches,
    }


def _percent(part: int, whole: int) -> int:
    """Whole percentage, halves rounded up. Integers only, so no float is involved."""
    return (200 * part + whole) // (2 * whole)


def margin_percent(period: dict[str, int]) -> int:
    """How much of the income is left as net result."""
    return _percent(period["net"], period["gross"]) if period["gross"] else 0


def change_percent(now: int, before: int) -> int | None:
    """Change against the previous value, or None if there is nothing to compare."""
    return _percent(now - before, abs(before)) if before else None


def changes(now: dict[str, int], before: dict[str, int] | None) -> dict[str, int | None]:
    """Change of each total against the previous period, if there is one."""
    return {
        key: change_percent(now[key], before[key]) if before else None
        for key in ("net", "gross", "costs", "trips")
    }


def cost_breakdown(settled: Iterable[SettledTrip], lunch_per_day: int) -> dict[str, int]:
    items = _complete(settled)
    return {
        "fuel": sum(item.trip.fuel for item in items),
        "tolls": sum(item.trip.tolls for item in items),
        "loading": sum(item.trip.loading for item in items),
        "driver_pay": sum(item.driver_pay for item in items),
        "lunches": _lunches(items, lunch_per_day),
    }


def paid_between(settled: Iterable[SettledTrip], start: date, end: date) -> list[SettledTrip]:
    """Trips whose driver is paid in the period, even if the trip was before it.

    Only the payment moves: income and net stay in the period of the trip.
    """
    return [i for i in settled if start <= (i.trip.pay_date or i.trip.trip_date) <= end]


def matching(
    settled: Iterable[SettledTrip],
    driver: str | None = None, plate: str | None = None, client: str | None = None,
) -> list[SettledTrip]:
    """Trips that meet every filter given."""
    return [
        i for i in settled
        if driver in (None, i.trip.driver_name)
        and plate in (None, i.trip.plate)
        and client in (None, i.trip.client)
    ]


def rank_by(
    settled: Iterable[SettledTrip],
    key: Callable[[SettledTrip], str],
    value: Callable[[SettledTrip], int],
) -> list[dict]:
    """Add up `value` per `key` over complete trips, highest first."""
    groups = defaultdict(lambda: {"value": 0, "trips": 0})
    for item in _complete(settled):
        group = groups[key(item)]
        group["value"] += value(item)
        group["trips"] += 1
    rows = [{"name": name, **group} for name, group in groups.items()]
    return sorted(rows, key=lambda row: (-row["value"], row["name"]))
