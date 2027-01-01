"""Turn the rows of the trip spreadsheet into trips. No web or network access here.

Messages are in Spanish because the dashboard shows them to the user.
"""

from collections.abc import Iterable

from settlement.table import SheetError, day, money, read_table, text
from settlement.trips import Trip

ID = "N° Viaje"
DAY = "Fecha"
PAY_DAY = "Fecha Pago"  # optional: only when a late trip is paid in another fortnight
TOLL_COUNT = "Cant. Peajes"  # optional: only used to compare with the invoices
TEXTS = {
    "plate": "Placa",
    "driver_name": "Conductor",
    "client": "Cliente",
    "origin": "Origen",
    "destination": "Destino",
}
AMOUNTS = {
    "gross": "Total Bruto",
    "fuel": "Combustible",
    "tolls": "Total Peajes",
    "loading": "Valor Cargue",
    "driver_pay": "Pago Conductor",
}
COLUMNS = [ID, DAY, *TEXTS.values(), *AMOUNTS.values()]
# A row with none of these is an unused template, even if it has an id and a date.
USED = [*TEXTS.values(), "Total Bruto", "Combustible"]


def _trip(cells: dict[str, str]) -> Trip:
    text(cells, ID)
    text(cells, "Conductor")
    trip_date = day(cells, DAY)
    pay_date = day(cells, PAY_DAY) if cells[PAY_DAY] else None
    if pay_date and pay_date < trip_date:
        raise ValueError(f"«{PAY_DAY}» es anterior al viaje")
    return Trip(
        trip_id=cells[ID],
        trip_date=trip_date,
        driver_id=cells["Conductor"],  # the sheet has no separate driver id
        pay_date=pay_date,
        toll_count=int(cells[TOLL_COUNT]) if cells[TOLL_COUNT].isdecimal() else None,
        **{field: cells[column] for field, column in TEXTS.items()},
        **{field: money(cells, column) for field, column in AMOUNTS.items()},
    )


def read_sheet(rows: Iterable[list]) -> list[Trip]:
    """Read every trip, or raise SheetError without returning a partial result."""
    trips: dict[str, Trip] = {}
    problems = []
    for number, cells in read_table(rows, COLUMNS, USED, optional=[PAY_DAY, TOLL_COUNT]):
        try:
            trip = _trip(cells)
            if trip.trip_id in trips:
                raise ValueError("el número de viaje está repetido")
            trips[trip.trip_id] = trip
        except ValueError as error:
            problems.append(f"Fila {number} ({cells[ID] or 'sin número'}): {error}")
    if problems:
        raise SheetError(problems)
    if not trips:
        raise SheetError(["La hoja no tiene viajes"])
    return list(trips.values())
