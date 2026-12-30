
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
