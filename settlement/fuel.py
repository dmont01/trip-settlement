"""Kilometers and real fuel consumption. No web or file access here.

Distances are whole meters and fuel is thousandths of a gallon, so nothing is lost
by rounding until the final result.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from settlement.table import day, money, parse_rows, read_table, required_money, text

COLUMNS = ["Fecha", "Placa", "Galones", "Precio / Galón", "Valor Tanqueado"]
FULL = "Tanque Lleno"  # optional: «Sí» when the tank was filled up
GALLONS = re.compile(r"(\d+)(?:\.(\d{1,3}))?")
MAX_GAP = 15  # days between two fills; more means that some are missing
TOLERANCE = 5  # percent between gallons × price and the amount paid


@dataclass(frozen=True)
class Fill:
    filled_on: date
    plate: str
    gallons: int  # thousandths of a gallon
    price: int | None  # whole pesos per gallon
    amount: int
    full: bool = False

    @property
    def doubtful(self) -> bool:
        """True when gallons × price is far from the amount paid."""
        if not self.price:
            return False
        expected = self.gallons * self.price
        return abs(expected - self.amount * 1000) * 100 > self.amount * 1000 * TOLERANCE


@dataclass(frozen=True)
class DayMileage:
    day: date
    plate: str
    meters: int


@dataclass(frozen=True)
class Consumption:
    """Distance between the first and last fill, and the fuel that covered it."""

    start: date
    end: date
    meters: int
    gallons: int
    missing_days: int  # days without GPS data: the result would be too low
    exact: bool  # True only between two full tanks

    @property
    def km_per_gallon(self) -> float | None:
        if self.missing_days or not self.gallons:
            return None
        return round(self.meters / self.gallons, 1)


def _fill(cells: dict[str, str]) -> Fill:
    match = GALLONS.fullmatch(text(cells, "Galones"))
    if not match:
        raise ValueError(f"«Galones» debe ser como 8.969: {cells['Galones']}")
    return Fill(
        filled_on=day(cells, "Fecha"),
        plate=text(cells, "Placa"),
        gallons=int(match[1]) * 1000 + int((match[2] or "0").ljust(3, "0")),
        price=money(cells, "Precio / Galón"),
        amount=required_money(cells, "Valor Tanqueado"),
        full=cells[FULL].casefold() in ("sí", "si"),
    )


def read_fills(rows: Iterable[list]) -> list[Fill]:
    used = ["Placa", "Galones", "Valor Tanqueado"]
    return parse_rows(read_table(rows, COLUMNS, used, optional=[FULL]), _fill)


def meters_between(mileage: Iterable[DayMileage], plate: str, start: date, end: date) -> int | None:
    """Distance recorded in the period, or None if the GPS has no data for it."""
    found = [item.meters for item in mileage if item.plate == plate and start <= item.day <= end]
    return sum(found) if found else None


def _latest_stretch(fills: list[Fill]) -> list[Fill]:
    """The most recent fills in a row, on two days or more, without a long gap.

    A long gap means fills were not written down: their kilometers would count
    without their gallons, and the vehicle would seem to use almost nothing.
    """
    stretches: list[list[Fill]] = []
    for fill in sorted(fills, key=lambda f: f.filled_on):
        if stretches and (fill.filled_on - stretches[-1][-1].filled_on).days <= MAX_GAP:
            stretches[-1].append(fill)
        else:
            stretches.append([fill])
    useful = [s for s in stretches if s[0].filled_on < s[-1].filled_on]
    return useful[-1] if useful else []


def consumption(fills: Iterable[Fill], mileage: Iterable[DayMileage], plate: str) -> Consumption | None:
    """Kilometers from one fill to the last one, and the gallons put in after the first.

    Between two full tanks it is exact: the fuel added is the fuel used. Without that
    mark every fill is used and the result is only an estimate.
    """
    own = _latest_stretch([f for f in fills if f.plate == plate])
    full = [f for f in own if f.full]
    exact = len({f.filled_on for f in full}) >= 2
    limits = full if exact else own
    if not limits:
        return None
    start, end = limits[0].filled_on, limits[-1].filled_on
    meters = {item.day: item.meters for item in mileage if item.plate == plate}
    days = [start + timedelta(days=n) for n in range((end - start).days)]
    return Consumption(
        start=start,
        end=end,
        meters=sum(meters.get(d, 0) for d in days),
        gallons=sum(f.gallons for f in own if start < f.filled_on <= end),
        missing_days=sum(d not in meters for d in days),
        exact=exact,
    )
