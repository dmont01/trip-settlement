from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from settlement.table import SheetError, day, parse_rows, read_table, required_money, text

DEFAULT_DRIVER = "*"  # its rates apply to every driver without their own
RATE_COLUMNS = ["Conductor", "Tarifa", "Desde"]
EVERYONE = "Todos"  # how the sheet writes the default driver


@dataclass(frozen=True)
class DriverRate:
    driver_id: str
    amount: int  # whole Colombian pesos
    valid_from: date


def rate_for(
    rates: list[DriverRate],
    driver_id: str,
    trip_date: date,
) -> int:
    """Return the rate in force for a driver on the given date."""

    driver_rates = [
        rate for rate in rates
        if rate.driver_id == driver_id
    ] or [
        rate for rate in rates
        if rate.driver_id == DEFAULT_DRIVER
    ]

    if not driver_rates:
        raise ValueError(
            f"No rates found for driver {driver_id}"
        )

    effective_dates = [
        rate.valid_from for rate in driver_rates
    ]

    if len(effective_dates) != len(set(effective_dates)):
        raise ValueError(
            f"Duplicate effective dates for driver {driver_id}"
        )

    applicable_rates = [
        rate for rate in driver_rates
        if rate.valid_from <= trip_date
    ]

    if not applicable_rates:
        raise ValueError(
            f"No applicable rate for driver {driver_id} "
            f"on {trip_date}"
        )

    latest_rate = max(
        applicable_rates,
        key=lambda rate: rate.valid_from,
    )

    return latest_rate.amount


def read_rates(rows: Iterable[list]) -> list[DriverRate]:
    """Read the rates written in the spreadsheet."""
    def parse(cells: dict[str, str]) -> DriverRate:
        name = text(cells, "Conductor")
        return DriverRate(
            DEFAULT_DRIVER if name == EVERYONE else name,
            required_money(cells, "Tarifa"), day(cells, "Desde"))

    rates = parse_rows(read_table(rows, RATE_COLUMNS, ["Conductor", "Tarifa"]), parse)
    keys = [(rate.driver_id, rate.valid_from) for rate in rates]
    if len(keys) != len(set(keys)):
        raise SheetError(["hay dos tarifas del mismo conductor con la misma fecha"])
    return rates


def merge_rates(base: Iterable[DriverRate], newer: Iterable[DriverRate]) -> list[DriverRate]:
    """Add the newer rates. One with the same driver and date replaces the base one."""
    merged = {(rate.driver_id, rate.valid_from): rate for rate in [*base, *newer]}
    return list(merged.values())
