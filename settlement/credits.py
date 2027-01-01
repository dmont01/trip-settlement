"""Credits and their payments. No web or file access here.

The balance is an estimate: the lender's own figure may include late fees or discounts.
"""

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from settlement.table import SheetError, day, parse_rows, read_table, required_money, text

CREDIT_COLUMNS = [
    "N° Crédito", "Fecha", "Entidad", "Concepto", "Placa", "Valor Financiado",
    "N° Cuotas", "Valor Cuota", "Primer Vencimiento",
]
PAYMENT_COLUMNS = ["Fecha Pago", "N° Crédito", "Valor Pagado"]


@dataclass(frozen=True)
class Credit:
    number: str
    granted_on: date
    lender: str
    concept: str
    plate: str
    financed: int
    installments: int
    installment: int
    first_due: date


@dataclass(frozen=True)
class Payment:
    paid_on: date
    credit: str
    amount: int


@dataclass(frozen=True)
class CreditStatus:
    credit: Credit
    paid: int

    @property
    def total(self) -> int:
        return self.credit.installments * self.credit.installment

    @property
    def interest(self) -> int:
        return self.total - self.credit.financed

    @property
    def balance(self) -> int:
        return max(0, self.total - self.paid)

    @property
    def covered(self) -> int:
        """Whole installments already covered by the payments."""
        return min(self.credit.installments, self.paid // self.credit.installment)

    @property
    def next_due(self) -> date | None:
        return _add_months(self.credit.first_due, self.covered) if self.balance else None

    def overdue(self, today: date) -> bool:
        return self.next_due is not None and self.next_due < today


def _add_months(start: date, months: int) -> date:
    """Same day some months later, or the last day of a shorter month."""
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    return date(year, month + 1, min(start.day, calendar.monthrange(year, month + 1)[1]))


def _credit(cells: dict[str, str]) -> Credit:
    count = text(cells, "N° Cuotas")
    if not count.isdecimal() or int(count) == 0:
        raise ValueError(f"«N° Cuotas» no es válido: {count}")
    credit = Credit(
        number=text(cells, "N° Crédito"),
        granted_on=day(cells, "Fecha"),
        lender=cells["Entidad"],
        concept=cells["Concepto"],
        plate=cells["Placa"],
        financed=required_money(cells, "Valor Financiado"),
        installments=int(count),
        installment=required_money(cells, "Valor Cuota"),
        first_due=day(cells, "Primer Vencimiento"),
    )
    if not credit.installment or credit.installments * credit.installment < credit.financed:
        raise ValueError("las cuotas suman menos que el valor financiado")
    return credit


def read_credits(rows: Iterable[list]) -> list[Credit]:
    credits = parse_rows(
        read_table(rows, CREDIT_COLUMNS, ["N° Crédito", "Concepto", "Valor Financiado"]), _credit)
    numbers = [credit.number for credit in credits]
    repeated = sorted({number for number in numbers if numbers.count(number) > 1})
    if repeated:
        raise SheetError([f"El crédito {number} está repetido" for number in repeated])
    return credits


def read_payments(rows: Iterable[list]) -> list[Payment]:
    return parse_rows(
        read_table(rows, PAYMENT_COLUMNS, ["N° Crédito", "Valor Pagado"]),
        lambda cells: Payment(
            day(cells, "Fecha Pago"), text(cells, "N° Crédito"), required_money(cells, "Valor Pagado")))


def credit_statuses(credits: list[Credit], payments: list[Payment]) -> list[CreditStatus]:
    """What has been paid of each credit. A payment of an unknown credit is an error."""
    known = {credit.number for credit in credits}
    unknown = sorted({payment.credit for payment in payments} - known)
    if unknown:
        raise SheetError([f"Hay pagos del crédito {number}, que no está registrado" for number in unknown])
    return [
        CreditStatus(credit, sum(p.amount for p in payments if p.credit == credit.number))
        for credit in credits
    ]
