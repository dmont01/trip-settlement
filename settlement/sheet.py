"""Turn the rows of the trip spreadsheet into trips. No web or network access here.

Messages are in Spanish because the dashboard shows them to the user.
"""

import re
from collections.abc import Iterable
from datetime import date

from settlement.trips import Trip

ID = "N° Viaje"
DAY = "Fecha"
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
# "$1,240,000" or "1240000". "$1.240" is rejected: it could mean two amounts.
MONEY = re.compile(r"\$?(\d{1,3}(,\d{3})+|\d+)")


class SheetError(ValueError):
    """The sheet cannot be used. Lists every problem, not just the first."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


def _money(value: str, column: str) -> int | None:
    if not value:
        return None
    if not MONEY.fullmatch(value):
        raise ValueError(f"«{column}» tiene un importe no válido: {value}")
    return int(value.replace("$", "").replace(",", ""))


def _trip(cells: dict[str, str]) -> Trip:
    if not cells[ID]:
        raise ValueError(f"falta «{ID}»")
    if not cells["Conductor"]:
        raise ValueError("falta «Conductor»")
    try:
        day = date.fromisoformat(cells[DAY])
    except ValueError:
        raise ValueError(f"«{DAY}» no es válida: {cells[DAY] or 'vacía'}") from None
    return Trip(
        trip_id=cells[ID],
        trip_date=day,
        driver_id=cells["Conductor"],  # the sheet has no separate driver id
        **{field: cells[column] for field, column in TEXTS.items()},
        **{field: _money(cells[column], column) for field, column in AMOUNTS.items()},
    )


def read_sheet(rows: Iterable[list]) -> list[Trip]:
    """Read every trip, or raise SheetError without returning a partial result."""
    # Collapse spaces so "Agro Valle " and "Agro Valle" are the same client.
    table = [[" ".join(str(cell).split()) for cell in row] for row in rows]
    start = next((i for i, row in enumerate(table) if ID in row), None)
    if start is None:
        raise SheetError([f"No se encontró la columna «{ID}»"])
    header = table[start]
    missing = [name for name in COLUMNS if name not in header]
    if missing:
        raise SheetError([f"Falta la columna «{name}»" for name in missing])
    position = {name: header.index(name) for name in COLUMNS}

    trips: dict[str, Trip] = {}
    problems = []
    for number, row in enumerate(table[start + 1:], start=start + 2):
        cells = {name: row[i] if i < len(row) else "" for name, i in position.items()}
        if not any(cells[name] for name in USED):
            continue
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
