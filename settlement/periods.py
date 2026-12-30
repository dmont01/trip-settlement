import calendar
from datetime import date


def settlement_period(current_date: date) -> tuple[date, date]:
    """Return the settlement period containing the given date."""

    year = current_date.year
    month = current_date.month

    if current_date.day <= 15:
        return (
            date(year, month, 1),
            date(year, month, 15),
        )

    last_day = calendar.monthrange(year, month)[1]

    return (
        date(year, month, 16),
        date(year, month, last_day),
    )
