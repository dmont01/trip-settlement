"""Result of each vehicle: trips, expenses, kilometers and consumption."""

from collections.abc import Iterable
from datetime import date

from settlement.expenses import Expense, expense_total
from settlement.fuel import DayMileage, Fill, consumption, meters_between
from settlement.summary import SettledTrip, matching, totals


def vehicle_results(
    items: list[SettledTrip],
    expenses: list[Expense],
    fills: list[Fill],
    mileage: Iterable[DayMileage],
    start: date,
    end: date,
) -> list[dict]:
    """One row per vehicle with trips or expenses in the period, best result first.

    `items` and `expenses` are those of the period. Consumption uses every fill there
    is, because it needs at least two.
    """
    mileage = list(mileage)
    rows = []
    for plate in {i.trip.plate for i in items} | {e.plate for e in expenses}:
        trips = totals(matching(items, plate=plate), lunch_per_day=0)
        spent = expense_total(expenses, plate)
        meters = meters_between(mileage, plate, start, end)
        used = consumption(fills, mileage, plate)
        rows.append({
            "plate": plate,
            **trips,
            "expenses": spent,
            "after_expenses": trips["net"] - spent,
            "km": None if meters is None else round(meters / 1000),
            "consumption": used and {
                "start": used.start, "end": used.end, "exact": used.exact,
                "missing_days": used.missing_days, "km_per_gallon": used.km_per_gallon,
                "km": round(used.meters / 1000), "gallons": round(used.gallons / 1000, 1),
            },
        })
    return sorted(rows, key=lambda row: (-row["after_expenses"], row["plate"]))
