"""What happened on one day: trips, kilometers, and tolls written next to those billed."""

from collections.abc import Iterable
from datetime import date, timedelta

from settlement.fuel import DayMileage, meters_between
from settlement.summary import SettledTrip
from settlement.tolls import Toll, compare_tolls


def day_to_show(items: Iterable[SettledTrip], today: date) -> date | None:
    """Yesterday if it had trips. If not, the last day that has them, never a future one."""
    days = {item.trip.trip_date for item in items if item.trip.trip_date <= today}
    yesterday = today - timedelta(days=1)
    return yesterday if yesterday in days else max(days, default=None)


def day_report(
    items: Iterable[SettledTrip], tolls: Iterable[Toll], mileage: Iterable[DayMileage], day: date,
) -> dict:
    """One row per vehicle that had trips, billed tolls or movement that day."""
    items = [item for item in items if item.trip.trip_date == day]
    mileage = list(mileage)
    compared = {row["plate"]: row for row in compare_tolls(items, tolls, day, day)["days"]}
    moved = {item.plate for item in mileage if item.day == day and item.meters > 0}
    unwritten = {item.trip.plate for item in items if item.trip.tolls is None}
    rows = []
    for plate in sorted({item.trip.plate for item in items} | compared.keys() | moved):
        meters = meters_between(mileage, plate, day, day)
        row = compared.get(plate, {"noted": 0, "noted_passes": 0, "passes": 0, "billed": 0, "state": "none"})
        rows.append({
            "plate": plate,
            "trips": sum(item.trip.plate == plate for item in items),
            "km": None if meters is None else round(meters / 1000),
            **{name: row[name] for name in ("noted", "noted_passes", "billed", "passes", "state")},
            # A trip without its tolls written is not a trip without tolls.
            **({"noted": None, "noted_passes": None} if plate in unwritten else {}),
        })
    known = [row["km"] for row in rows if row["km"] is not None]
    noted = [row["noted"] for row in rows if row["noted"] is not None]
    return {
        "day": day,
        "trips": len(items),
        "pending": sum(item.trip.pending for item in items),
        "km": sum(known) if known else None,
        "km_missing": len(rows) - len(known),  # vehicles without GPS data: unknown, not zero
        "noted": sum(noted) if noted else None,
        "billed": sum(row["billed"] for row in rows),
        "vehicles": rows,
    }
