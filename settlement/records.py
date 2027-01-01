"""Everything the spreadsheet has besides the trips. No web or file access here."""

from __future__ import annotations  # a field may be called like its module

from collections.abc import Callable
from dataclasses import dataclass, field

from settlement import credits, documents, expenses, fuel, personal
from settlement.rates import RATE_COLUMNS, DriverRate, read_rates
from settlement.table import SheetError

# Tab of the spreadsheet: the field it fills, how it is read, and the only columns
# that are kept. Every tab is optional.
TABS: dict[str, tuple[str, Callable, list[str]]] = {
    "Gastos Vehículos": ("expenses", expenses.read_expenses, expenses.COLUMNS),
    "Control Combustible": ("fills", fuel.read_fills, [*fuel.COLUMNS, fuel.FULL]),
    "Créditos": ("credits", credits.read_credits, credits.CREDIT_COLUMNS),
    "Pagos Créditos": ("payments", credits.read_payments, credits.PAYMENT_COLUMNS),
    "Vehículos": ("vehicle_documents", documents.read_vehicle_documents, documents.VEHICLE_COLUMNS),
    "Conductores": ("driver_documents", documents.read_driver_documents, documents.DRIVER_COLUMNS),
    "Tarifas": ("rates", read_rates, RATE_COLUMNS),
    "Familia y Personal": ("movements", personal.read_movements, personal.COLUMNS),
}


@dataclass(frozen=True)
class Records:
    expenses: list[expenses.Expense] = field(default_factory=list)
    fills: list[fuel.Fill] = field(default_factory=list)
    credits: list[credits.Credit] = field(default_factory=list)
    payments: list[credits.Payment] = field(default_factory=list)
    vehicle_documents: list[documents.Document] = field(default_factory=list)
    driver_documents: list[documents.Document] = field(default_factory=list)
    rates: list[DriverRate] = field(default_factory=list)
    movements: list[personal.Movement] = field(default_factory=list)


def keep_columns(rows: list[list], columns: list[str]) -> list[list[str]]:
    """Drop every other column, so identity numbers and phones are never stored.

    Rows above the titles are emptied, not removed: errors still name the right row.
    """
    table = [[" ".join(str(cell).split()) for cell in row] for row in rows]
    start = next((i for i, row in enumerate(table) if columns[0] in row), None)
    if start is None:
        return []
    places = [i for i, name in enumerate(table[start]) if name in columns]
    return [[]] * start + [[row[i] if i < len(row) else "" for i in places] for row in table[start:]]


def read_records(tabs: dict[str, list[list]]) -> Records:
    """Read every tab present, or raise SheetError with the problems of all of them."""
    found, problems = {}, []
    for name, rows in tabs.items():
        target, read, _ = TABS[name]
        try:
            found[target] = read(rows)
        except SheetError as error:
            problems += [f"{name}: {problem}" for problem in error.problems]
    records = Records(**found)
    if not problems:
        try:
            credits.credit_statuses(records.credits, records.payments)
        except SheetError as error:
            problems = [f"Pagos Créditos: {problem}" for problem in error.problems]
    if problems:
        raise SheetError(problems)
    return records
