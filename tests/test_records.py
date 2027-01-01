from datetime import date

import pytest

from settlement.credits import credit_statuses, read_credits, read_payments
from settlement.documents import read_driver_documents, read_vehicle_documents
from settlement.expenses import expense_total, expenses_between, read_expenses
from settlement.personal import read_movements
from settlement.rates import DriverRate, merge_rates, rate_for, read_rates
from settlement.records import keep_columns, read_records
from settlement.table import SheetError

EXPENSES = ["Fecha Pago", "Placa", "Tipo", "Descripción", "Proveedor", "Valor", "Estado", "Factura"]
CREDITS = ["N° Crédito", "Fecha", "Entidad", "Concepto", "Placa", "Valor Financiado",
           "N° Cuotas", "Valor Cuota", "Primer Vencimiento"]
CREDIT = ["C1", "2026-10-05", "Demo", "Seguro", "DEMO-01", "$1,200,000", "3", "$450,000", "2026-11-30"]
PAYMENTS = ["Fecha Pago", "N° Crédito", "Valor Pagado"]


def expense(day="2026-10-05", plate="DEMO-01", value="$100,000", state="Pagado"):
    return [day, plate, "Seguro", "SOAT", "Demo", value, state, ""]


def test_an_expense_counts_in_full_on_the_day_it_is_paid():
    expenses = read_expenses([EXPENSES, expense(value="$1,200,000"), expense("2026-11-01")])
    october = expenses_between(expenses, date(2026, 10, 1), date(2026, 10, 31))
    assert expense_total(october) == 1_200_000


def test_a_pending_expense_is_kept_but_not_subtracted():
    expenses = read_expenses([EXPENSES, expense(), expense(state="Pendiente")])
    assert len(expenses) == 2
    assert expense_total(expenses) == 100_000


@pytest.mark.parametrize("bad", [
    {"value": ""}, {"value": "$1.200"}, {"state": "Quizás"}, {"day": "ayer"}, {"plate": ""},
])
def test_a_wrong_expense_names_its_row(bad):
    with pytest.raises(SheetError, match="Fila 3"):
        read_expenses([EXPENSES, expense(), expense(**bad)])


def credit_status(*payments):
    rows = [["2026-11-30", "C1", value] for value in payments]
    [status] = credit_statuses(read_credits([CREDITS, CREDIT]), read_payments([PAYMENTS, *rows]))
    return status


def test_credit_interest_balance_and_next_due():
    status = credit_status("$450,000")
    assert (status.total, status.interest, status.balance) == (1_350_000, 150_000, 900_000)
    assert (status.covered, status.next_due) == (1, date(2026, 12, 30))


def test_a_partial_payment_does_not_cover_an_installment():
    status = credit_status("$200,000")
    assert (status.covered, status.balance, status.next_due) == (0, 1_150_000, date(2026, 11, 30))


def test_due_dates_use_the_last_day_of_short_months():
    credit = CREDIT[:6] + ["4", "$450,000", "2026-11-30"]
    [status] = credit_statuses(
        read_credits([CREDITS, credit]), read_payments([PAYMENTS, ["2026-12-01", "C1", "$1,350,000"]]))
    assert status.next_due == date(2027, 2, 28)


def test_overdue_starts_the_day_after_the_due_date():
    status = credit_status()
    assert not status.overdue(date(2026, 11, 30))
    assert status.overdue(date(2026, 12, 1))


def test_a_paid_credit_has_no_next_due():
    status = credit_status("$1,350,000")
    assert (status.balance, status.next_due, status.overdue(date(2030, 1, 1))) == (0, None, False)


@pytest.mark.parametrize("position, value", [(6, "0"), (6, "tres"), (7, "$100"), (7, "$0")])
def test_impossible_credits_are_rejected(position, value):
    row = [value if i == position else cell for i, cell in enumerate(CREDIT)]
    with pytest.raises(SheetError):
        read_credits([CREDITS, row])


def test_a_payment_of_an_unknown_credit_is_reported_with_its_tab():
    tabs = {"Créditos": [CREDITS, CREDIT], "Pagos Créditos": [PAYMENTS, ["2026-11-30", "C9", "$1"]]}
    with pytest.raises(SheetError, match="Pagos Créditos: .*C9"):
        read_records(tabs)


def test_document_status():
    header = ["Placa", "Vencimiento SOAT", "Vencimiento Tecnicomecánica", "Estado"]
    documents = read_vehicle_documents([
        header, ["A", "2026-12-31", "31/01/2027", "Activo"], ["B", "2027-02-01", "", "Activo"],
        ["C", "2020-01-01", "2020-01-01", "Inactivo"],
    ])
    today = date(2027, 1, 1)
    assert [d.status(today) for d in documents] == ["expired", "soon", "ok", "unknown"]


def test_identity_numbers_and_phones_are_never_kept():
    rows = [[], ["", "Nombre Conductor", "N° Documento", "Vencimiento ARL", "Teléfono Móvil"],
            ["", "Ana", "123456", "2027-01-01", "300"]]
    kept = keep_columns(rows, ["Nombre Conductor", "Vencimiento ARL"])
    assert kept == [[], ["Nombre Conductor", "Vencimiento ARL"], ["Ana", "2027-01-01"]]
    assert read_driver_documents(kept)[0].owner == "Ana"


def test_a_new_rate_does_not_change_earlier_trips():
    base = [DriverRate("*", 50_000, date(2026, 1, 1))]
    rates = merge_rates(base, read_rates([["Conductor", "Tarifa", "Desde"], ["Todos", "$60,000", "2027-01-01"]]))
    assert rate_for(rates, "Ana", date(2026, 12, 31)) == 50_000
    assert rate_for(rates, "Ana", date(2027, 1, 1)) == 60_000


def test_the_sheet_corrects_a_rate_with_the_same_date():
    day = date(2026, 1, 1)
    assert merge_rates([DriverRate("*", 1, day)], [DriverRate("*", 2, day)]) == [DriverRate("*", 2, day)]


def test_personal_movements_need_a_known_group():
    header = ["Fecha", "Grupo", "Persona", "Concepto", "Valor"]
    assert read_movements([header, ["2026-12-01", "Familia", "A", "", "$5"]])[0].amount == 5
    with pytest.raises(SheetError, match="Grupo"):
        read_movements([header, ["2026-12-01", "Empresa", "A", "", "$5"]])


def test_problems_of_every_tab_are_reported_together():
    with pytest.raises(SheetError) as error:
        read_records({"Gastos Vehículos": [EXPENSES, expense(value="x")], "Créditos": [["otra"]]})
    assert [problem.split(":")[0] for problem in error.value.problems] == ["Gastos Vehículos", "Créditos"]
