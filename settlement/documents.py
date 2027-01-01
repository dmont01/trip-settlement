"""Documents that expire: SOAT, vehicle inspection and the drivers' ARL."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from settlement.table import day, read_table

VEHICLE_COLUMNS = ["Placa", "Vencimiento SOAT", "Vencimiento Tecnicomecánica", "Estado"]
# Only these: the identity number and the phone are never read.
DRIVER_COLUMNS = ["Nombre Conductor", "Vencimiento ARL"]
WARNING_DAYS = 30


@dataclass(frozen=True)
class Document:
    owner: str
    name: str
    expires: date | None  # None when the date is missing or cannot be read

    def status(self, today: date) -> str:
        if self.expires is None:
            return "unknown"
        left = (self.expires - today).days
        return "expired" if left < 0 else "soon" if left <= WARNING_DAYS else "ok"


def _document(cells: dict[str, str], owner: str, name: str) -> Document:
    try:
        expires = day(cells, f"Vencimiento {name}")
    except ValueError:
        expires = None
    return Document(cells[owner], name, expires)


def read_vehicle_documents(rows: Iterable[list]) -> list[Document]:
    return [
        _document(cells, "Placa", name)
        for _, cells in read_table(rows, VEHICLE_COLUMNS, ["Placa"])
        if cells["Estado"].casefold() != "inactivo"
        for name in ("SOAT", "Tecnicomecánica")
    ]


def read_driver_documents(rows: Iterable[list]) -> list[Document]:
    return [
        _document(cells, "Nombre Conductor", "ARL")
        for _, cells in read_table(rows, DRIVER_COLUMNS, ["Nombre Conductor"])
    ]
