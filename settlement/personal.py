"""Family payments and personal expenses, always apart from the company's result."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from settlement.table import day, parse_rows, read_table, required_money, text

COLUMNS = ["Fecha", "Grupo", "Persona", "Concepto", "Valor"]
GROUPS = ["Familia", "Personal"]


@dataclass(frozen=True)
class Movement:
    day: date
    group: str
    person: str
    concept: str
    amount: int


def _movement(cells: dict[str, str]) -> Movement:
    if cells["Grupo"] not in GROUPS:
        raise ValueError(f"«Grupo» debe ser {' o '.join(GROUPS)}")
    return Movement(
        day(cells, "Fecha"), cells["Grupo"], text(cells, "Persona"),
        cells["Concepto"], required_money(cells, "Valor"))


def read_movements(rows: Iterable[list]) -> list[Movement]:
    return parse_rows(read_table(rows, COLUMNS, ["Grupo", "Persona", "Concepto", "Valor"]), _movement)
