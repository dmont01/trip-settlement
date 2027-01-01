"""Vehicle expenses: maintenance, insurance, taxes, GPS... No web or file access here."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from settlement.table import day, parse_rows, read_table, required_money, text

COLUMNS = ["Fecha Pago", "Placa", "Tipo", "Descripción", "Proveedor", "Valor", "Estado", "Factura"]
USED = ["Placa", "Tipo", "Descripción", "Valor"]
STATES = ["Pagado", "Pendiente"]


@dataclass(frozen=True)
class Expense:
    """One expense in whole pesos. It counts in full on the day it is paid."""

    paid_on: date
    plate: str
    kind: str
    detail: str
    supplier: str
    amount: int
    pending: bool
    invoice: str


def _expense(cells: dict[str, str]) -> Expense:
    if cells["Estado"] not in STATES:
        raise ValueError(f"«Estado» debe ser {' o '.join(STATES)}")
    return Expense(
        paid_on=day(cells, "Fecha Pago"),
        plate=text(cells, "Placa"),
        kind=text(cells, "Tipo"),
        detail=cells["Descripción"],
        supplier=cells["Proveedor"],
        amount=required_money(cells, "Valor"),
        pending=cells["Estado"] == "Pendiente",
        invoice=cells["Factura"],
    )


def read_expenses(rows: Iterable[list]) -> list[Expense]:
    return parse_rows(read_table(rows, COLUMNS, USED), _expense)


def expenses_between(expenses: Iterable[Expense], start: date, end: date) -> list[Expense]:
    return sorted((e for e in expenses if start <= e.paid_on <= end), key=lambda e: e.paid_on)


def expense_total(expenses: Iterable[Expense], plate: str | None = None) -> int:
    """Add up what is already paid. Pending expenses are shown but not subtracted."""
    return sum(e.amount for e in expenses if not e.pending and plate in (None, e.plate))


def totals_by_kind(expenses: Iterable[Expense]) -> list[dict]:
    groups: dict[str, int] = {}
    for item in expenses:
        if not item.pending:
            groups[item.kind] = groups.get(item.kind, 0) + item.amount
    return [{"name": k, "value": v} for k, v in sorted(groups.items(), key=lambda g: (-g[1], g[0]))]
