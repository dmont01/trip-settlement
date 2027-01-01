"""Real tolls, taken from their electronic invoices, next to those written on the trips.

They are only compared. The trips, their costs and their profit do not change.
"""

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from settlement.invoices import Invoice
from settlement.summary import SettledTrip

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre"]
# «SERVICIO PEAJE CERRITO de el dia 3 de noviembre placa: ABC123 CATEGORIA B2»
PASS = re.compile(
    r"SERVICIO PEAJE (?P<booth>.+?) de[l ]*(?:el )?d[ií]a (?P<day>\d{1,2}) de (?P<month>\w+) "
    r"placa: ?(?P<plate>[\w-]+)(?: CATEGORIA (?P<category>\w+))?", re.I)


@dataclass(frozen=True)
class Toll:
    """One vehicle going through one toll."""

    key: str  # CUFE of its invoice
    number: str
    day: date  # when it passed, which can be before the invoice
    plate: str
    booth: str
    category: str
    amount: int  # whole pesos


def _toll(invoice: Invoice) -> Toll | None:
    found = PASS.fullmatch(invoice.concept.strip())
    if not found or found["month"].lower() not in MONTHS:
        return None
    month = MONTHS.index(found["month"].lower()) + 1
    # The text has no year. In January, a pass of December is from the year before.
    year = invoice.issued_on.year - (month > invoice.issued_on.month)
    try:
        day = date(year, month, int(found["day"]))
    except ValueError:
        return None
    return Toll(invoice.key, invoice.number, day, found["plate"].upper(), found["booth"].upper(),
                (found["category"] or "").upper(), invoice.total)


def read_tolls(invoices: Iterable[Invoice]) -> tuple[list[Toll], list[Invoice]]:
    """The tolls and, apart, the invoices that mention one but could not be understood."""
    tolls, unread = [], []
    for invoice in invoices:
        toll = _toll(invoice)
        if toll:
            tolls.append(toll)
        elif re.search(r"\bpeajes?\b", invoice.concept, re.I):
            unread.append(invoice)
    return sorted(tolls, key=lambda t: (t.day, t.plate, t.number)), unread


def _state(row: dict) -> str:
    if not row["noted"]:
        return "no_trip"
    if not row["passes"]:
        return "no_invoices"
    # Old data may not say how many tolls were written: then only the money is known.
    if row["noted_passes"] is None or row["passes"] == row["noted_passes"]:
        return "compared"
    return "fewer" if row["passes"] < row["noted_passes"] else "more"


def compare_tolls(items: Iterable[SettledTrip], tolls: Iterable[Toll], start: date, end: date) -> dict:
    """Written and billed tolls per vehicle and day.

    `items` are the trips of the period. The difference only uses the days with the same
    number of tolls on both sides: a missing invoice is not money saved.
    """
    days: dict[tuple[date, str], dict] = defaultdict(
        lambda: {"trips": 0, "noted": 0, "noted_passes": 0, "passes": 0, "billed": 0})
    for item in items:
        row = days[item.trip.trip_date, item.trip.plate]
        row["trips"] += 1
        row["noted"] += item.trip.tolls or 0
        if item.trip.toll_count is None or row["noted_passes"] is None:
            row["noted_passes"] = None
        else:
            row["noted_passes"] += item.trip.toll_count
    for toll in tolls:
        if start <= toll.day <= end:
            row = days[toll.day, toll.plate]
            row["passes"] += 1
            row["billed"] += toll.amount
    vehicles: dict[str, dict] = defaultdict(
        lambda: {"noted": 0, "passes": 0, "billed": 0, "difference": None, "days": 0, "review_days": 0})
    rows = []
    for (day, plate), row in sorted(days.items()):
        if not row["noted"] and not row["passes"]:
            continue
        state = _state(row)
        difference = row["billed"] - row["noted"] if state == "compared" else None
        rows.append({"day": day, "plate": plate, **row, "state": state, "difference": difference})
        total = vehicles[plate]
        for name in ("noted", "passes", "billed"):
            total[name] += row[name]
        if state == "compared":
            total["days"] += 1
            total["difference"] = (total["difference"] or 0) + difference
        elif state != "no_trip":
            total["review_days"] += 1
    return {"vehicles": [{"plate": plate, **vehicles[plate]} for plate in sorted(vehicles)], "days": rows}
