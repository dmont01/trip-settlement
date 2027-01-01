import pytest

from settlement.sheet import SheetError, read_sheet

HEADER = [
    "", "N° Viaje", "Fecha", "Placa", "Conductor", "Cliente", "Origen", "Destino",
    "¿Qué se llevó?", "Total Bruto", "Combustible", "Cant. Peajes", "Total Peajes",
    "Pago Cargue", "Valor Cargue", "Responsable Cargue", "Pago Conductor", "Total Neto",
]
TOP = [[], ["", "REGISTRO DE VIAJES"], HEADER]  # the first trip is on row 4


def row(**changes):
    values = {
        "N° Viaje": "V-1", "Fecha": "2026-02-10", "Placa": "DEMO-01", "Conductor": "Demo Driver",
        "Cliente": "Client", "Origen": "A", "Destino": "B", "Total Bruto": "$1,240,000",
        "Combustible": "$100,000", "Total Peajes": "$0", "Valor Cargue": "$0",
        "Pago Conductor": "$55,000",
    } | changes
    return [values.get(name, "") for name in HEADER]


def test_reads_a_trip_below_the_title_rows():
    [trip] = read_sheet([*TOP, row()])
    assert (trip.trip_id, trip.driver_id, trip.gross) == ("V-1", "Demo Driver", 1_240_000)
    assert (trip.fuel, trip.tolls, trip.loading, trip.driver_pay) == (100_000, 0, 0, 55_000)


def test_column_order_does_not_matter():
    flipped = [list(reversed(cells)) for cells in (HEADER, row())]
    [trip] = read_sheet(flipped)
    assert trip.gross == 1_240_000


def test_empty_amounts_and_short_rows_leave_the_trip_pending():
    # Google Sheets leaves out the empty cells at the end of a row.
    [trip] = read_sheet([*TOP, row()[:8]])
    assert trip.pending
    assert trip.driver_pay is None


def test_template_rows_are_ignored():
    template = row(**{
        "N° Viaje": "V-2", "Placa": "", "Conductor": "", "Cliente": "", "Origen": "",
        "Destino": "", "Total Bruto": "", "Combustible": "", "Total Peajes": "",
        "Pago Conductor": "",
    })
    assert len(read_sheet([*TOP, row(), template, []])) == 1


def test_extra_spaces_do_not_create_another_client():
    [trip] = read_sheet([*TOP, row(Cliente=" Agro  Valle ")])
    assert trip.client == "Agro Valle"


@pytest.mark.parametrize(
    "changes",
    [
        {"Total Bruto": "$1.240"},  # ambiguous: thousands or decimals?
        {"Combustible": "-$5,000"},
        {"Fecha": "2026-02-30"},
        {"Conductor": ""},
        {"N° Viaje": ""},
        {"N° Viaje": "V-1"},  # duplicate
    ],
)
def test_reports_the_row_of_a_wrong_trip(changes):
    bad = row(**({"N° Viaje": "V-2"} | changes))
    with pytest.raises(SheetError, match="Fila 5"):
        read_sheet([*TOP, row(), bad])


def test_reports_every_problem_at_once():
    rows = [*TOP, row(Fecha="ayer"), row(**{"N° Viaje": "V-2", "Combustible": "mucho"})]
    with pytest.raises(SheetError) as error:
        read_sheet(rows)
    assert len(error.value.problems) == 2


def test_a_missing_column_is_named():
    header = [name for name in HEADER if name != "Combustible"]
    with pytest.raises(SheetError, match="Combustible"):
        read_sheet([header])


@pytest.mark.parametrize("rows", [[], TOP])
def test_a_sheet_without_trips_is_an_error(rows):
    with pytest.raises(SheetError):
        read_sheet(rows)


def test_the_payment_date_is_optional_and_cannot_be_before_the_trip():
    header = [*HEADER, "Fecha Pago"]
    assert read_sheet([header, [*row(), ""]])[0].pay_date is None
    assert str(read_sheet([header, [*row(), "20/02/2026"]])[0].pay_date) == "2026-02-20"
    with pytest.raises(SheetError, match="anterior"):
        read_sheet([header, [*row(), "2026-02-01"]])


@pytest.mark.parametrize("written, count", [("3", 3), ("", None), ("tres", None)])
def test_the_number_of_tolls_is_only_informative(written, count):
    [trip] = read_sheet([*TOP, row(**{"Cant. Peajes": written})])
    assert trip.toll_count == count
