
from dataclasses import dataclass
from datetime import date

DEFAULT_DRIVER = "*"  # its rates apply to every driver without their own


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
