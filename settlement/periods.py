
import calendar
from datetime import date


def settlement_period(trip_date: date) -> tuple[date, date]:
    """Return the settlement period containing the trip date."""

    year = trip_date.year
    month = trip_date.month

    if trip_date.day <= 15:
        return (
            date(year, month, 1),
            date(year, month, 15),
        )

    last_day = calendar.monthrange(year, month)[1]

    return (
        date(year, month, 16),
        date(year, month, last_day),
    )


def month_period(trip_date: date) -> tuple[date, date]:
    """Return the whole month containing the trip date."""
    last_day = calendar.monthrange(trip_date.year, trip_date.month)[1]
    return trip_date.replace(day=1), trip_date.replace(day=last_day)
