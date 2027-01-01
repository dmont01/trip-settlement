"""Read the rows of any spreadsheet tab by column name. No web or file access here.

Messages are in Spanish because the dashboard shows them to the user.
"""

import re
from collections.abc import Callable, Iterable
from datetime import date, datetime
from typing import TypeVar

T = TypeVar("T")
# "$1,240,000" or "1240000". "$1.240" is rejected: it could mean two amounts.
MONEY = re.compile(r"\$?(\d{1,3}(,\d{3})+|\d+)")


class SheetError(ValueError):
    """The sheet cannot be used. Lists every problem, not just the first."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


def read_table(
    rows: Iterable[list], columns: list[str], used: list[str], optional: Iterable[str] = (),
) -> list[tuple[int, dict[str, str]]]:
    """Row number and cells of every used row, below the row that has the titles.

    A row with nothing in the `used` columns is an empty template and is ignored.
    """
    # Collapse spaces so "Agro Valle " and "Agro Valle" are the same client.
    table = [[" ".join(str(cell).split()) for cell in row] for row in rows]
    start = next((i for i, row in enumerate(table) if columns[0] in row), None)
    if start is None:
        raise SheetError([f"No se encontró la columna «{columns[0]}»"])
    header = table[start]
    missing = [name for name in columns if name not in header]
    if missing:
        raise SheetError([f"Falta la columna «{name}»" for name in missing])
    position = {name: header.index(name) for name in [*columns, *optional] if name in header}
    found = []
    for number, row in enumerate(table[start + 1:], start=start + 2):
        cells = {name: row[i] if i < len(row) else "" for name, i in position.items()}
        if any(cells[name] for name in used):
            found.append((number, {name: "" for name in optional} | cells))
    return found


def parse_rows(table: list[tuple[int, dict[str, str]]], parse: Callable[[dict], T]) -> list[T]:
    """Parse every row, or raise SheetError with all the rows that are wrong."""
    parsed, problems = [], []
    for number, cells in table:
        try:
            parsed.append(parse(cells))
        except ValueError as error:
            problems.append(f"Fila {number}: {error}")
    if problems:
        raise SheetError(problems)
    return parsed


def money(cells: dict[str, str], column: str) -> int | None:
    """Whole pesos, or None when the cell is empty: unknown is not zero."""
    value = cells[column]
    if not value:
        return None
    if not MONEY.fullmatch(value):
        raise ValueError(f"«{column}» tiene un importe no válido: {value}")
    return int(value.replace("$", "").replace(",", ""))


def day(cells: dict[str, str], column: str) -> date:
    """A date written as 2026-12-31 or 31/12/2026."""
    value = cells[column]
    for style in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, style).date()
        except ValueError:
            pass
    raise ValueError(f"«{column}» no es válida: {value or 'vacía'}")


def text(cells: dict[str, str], column: str) -> str:
    """A cell that cannot be empty."""
    if not cells[column]:
        raise ValueError(f"falta «{column}»")
    return cells[column]


def required_money(cells: dict[str, str], column: str) -> int:
    text(cells, column)
    return money(cells, column)
