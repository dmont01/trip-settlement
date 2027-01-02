"""What happened each day: trips, kilometers, and tolls and fuel written next to those billed."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta

from settlement.fuel import DayMileage, Fill
from settlement.invoices import Invoice
from settlement.summary import SettledTrip
from settlement.tolls import Toll, compare_tolls


def day_to_show(items: Iterable[SettledTrip], today: date) -> date | None:
    """Yesterday if it had trips. If not, the last day that has them, never a future one."""
    days = {item.trip.trip_date for item in items if item.trip.trip_date <= today}
    yesterday = today - timedelta(days=1)
    return yesterday if yesterday in days else max(days, default=None)


def _amounts(pairs: list[tuple[int, int]]) -> tuple[int | None, float | None]:
    """Total money and gallons, or nothing if there is no fill. Gallons come in thousandths."""
    if not pairs:
        return None, None
    return sum(amount for amount, _ in pairs), round(sum(gallons for _, gallons in pairs) / 1000, 1)


def _fuel(written: list[Fill], bills: list[Invoice]) -> dict | None:
    """The fuel of a trip is a cost assigned to it, not a fill, so it is not used here."""
    if not written and not bills:
        return None
    noted, noted_gallons = _amounts([(fill.amount, fill.gallons) for fill in written])
    billed, billed_gallons = _amounts([(bill.total, bill.gallons) for bill in bills])
    if noted is None:
        state = "not_noted"
    elif billed is None:
        state = "no_invoice"
    else:
        state = "same" if noted == billed else "different"
    return {"noted": noted, "noted_gallons": noted_gallons,
            "billed": billed, "billed_gallons": billed_gallons, "state": state}


def _known_sum(values: Iterable[int | None]) -> int | None:
    """None only when nothing is known: a missing figure is not zero."""
    known = [value for value in values if value is not None]
    return sum(known) if known else None


def _tolls_agree(row: dict) -> bool:
    return row["state"] == "none" and row["noted"] is not None or (
        row["state"] == "compared" and row["noted"] == row["billed"])


def _report(day: date, items: list[SettledTrip], tolls: list[Toll], meters: dict[str, int],
            fills: list[Fill], bills: list[Invoice], plate: str | None, mismatched: bool) -> dict | None:
    compared = {row["plate"]: row for row in compare_tolls(items, tolls, day, day)["days"]}
    plates = {item.trip.plate for item in items} | compared.keys() | {fill.plate for fill in fills}
    plates |= {bill.plate for bill in bills if bill.plate} | {name for name, moved in meters.items() if moved}
    rows = []
    for name in sorted(plates if plate is None else plates & {plate}):
        trips = [item.trip for item in items if item.trip.plate == name]
        toll = compared.get(name, {"noted": 0, "noted_passes": 0, "passes": 0, "billed": 0, "state": "none"})
        row = {
            "plate": name,
            "trips": len(trips),
            "pending": sum(trip.pending for trip in trips),
            "km": round(meters[name] / 1000) if name in meters else None,
            **{key: toll[key] for key in ("noted", "noted_passes", "billed", "passes", "state")},
            # A trip without its tolls written is not a trip without tolls.
            **({"noted": None, "noted_passes": None} if any(trip.tolls is None for trip in trips) else {}),
            "fuel": _fuel([f for f in fills if f.plate == name], [b for b in bills if b.plate == name]),
        }
        if not (mismatched and _tolls_agree(row)):
            rows.append(row)
    if not rows:
        return None
    fuel = [row["fuel"] for row in rows if row["fuel"]]
    return {
        "day": day,
        "trips": sum(row["trips"] for row in rows),
        "pending": sum(row["pending"] for row in rows),
        "km": _known_sum(row["km"] for row in rows),
        "km_missing": sum(row["km"] is None and row["trips"] > 0 for row in rows),
        "noted": _known_sum(row["noted"] for row in rows),
        "billed": sum(row["billed"] for row in rows),
        "fuel_noted": _known_sum(row["noted"] for row in fuel),
        "fuel_billed": _known_sum(row["billed"] for row in fuel),
        # Nobody knows whose they are, so they are only mentioned.
        "fuel_without_plate": sum(not bill.plate for bill in bills) if plate is None and not mismatched else 0,
        "vehicles": rows,
    }


def day_reports(
    items: Iterable[SettledTrip], tolls: Iterable[Toll], mileage: Iterable[DayMileage],
    fills: Iterable[Fill], invoices: Iterable[Invoice], start: date, end: date,
    plate: str | None = None, mismatched: bool = False,
) -> list[dict]:
    """The days between two dates with something to show, newest first.

    `plate` keeps one vehicle; `mismatched`, those whose tolls written and billed differ.
    """
    days: dict[date, tuple] = defaultdict(lambda: ([], [], defaultdict(int), [], []))

    def keep(day: date) -> bool:
        return start <= day <= end

    for item in items:
        if keep(item.trip.trip_date):
            days[item.trip.trip_date][0].append(item)
    for toll in tolls:
        if keep(toll.day):
            days[toll.day][1].append(toll)
    for entry in mileage:
        if keep(entry.day):
            days[entry.day][2][entry.plate] += entry.meters
    for fill in fills:
        if keep(fill.filled_on):
            days[fill.filled_on][3].append(fill)
    for invoice in invoices:
        if invoice.gallons and keep(invoice.issued_on):
            days[invoice.issued_on][4].append(invoice)
    reports = (_report(day, *days[day], plate, mismatched) for day in sorted(days, reverse=True))
    return [report for report in reports if report]
