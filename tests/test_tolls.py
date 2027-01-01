from datetime import date

import pytest

from settlement.invoices import Invoice
from settlement.rates import DriverRate
from settlement.summary import settle
from settlement.tolls import compare_tolls, read_tolls
from settlement.trips import Trip

START, END = date(2026, 12, 1), date(2026, 12, 31)


def invoice(day=3, plate="AAA111", total=16_100, concept=None, issued=None):
    text = f"SERVICIO PEAJE TUNEL DE LA LINEA de el dia {day} de diciembre placa: {plate} CATEGORIA B2"
    return Invoice(f"{day}{plate}{total}", "P1", issued or date(2026, 12, day), "Demo", total,
                   text if concept is None else concept, "", 0)


def trip(day, tolls, plate="AAA111", count=None):
    return Trip("T", date(2026, 12, day), plate, "Ana", "Ana", "C", "O", "D", 100_000, 0, tolls, 0, toll_count=count)


def compare(trips, invoices):
    items = settle(trips, [DriverRate("*", 1, date(2026, 1, 1))])
    return compare_tolls(items, read_tolls(invoices)[0], START, END)


def test_reads_what_the_invoice_says():
    [toll], unread = read_tolls([invoice()])
    assert (toll.day, toll.plate, toll.booth, toll.category, toll.amount) == (
        date(2026, 12, 3), "AAA111", "TUNEL DE LA LINEA", "B2", 16_100)
    assert unread == []


def test_a_december_pass_billed_in_january_is_from_the_year_before():
    [toll], _ = read_tolls([invoice(31, issued=date(2027, 1, 2))])
    assert toll.day == date(2026, 12, 31)


@pytest.mark.parametrize("concept", [
    "Recarga peajes", "SERVICIO PEAJE X de el dia 31 de febrero placa: AAA111", "PEAJE A; PEAJE B"])
def test_a_toll_that_is_not_understood_is_reported(concept):
    tolls, unread = read_tolls([invoice(concept=concept)])
    assert (tolls, len(unread)) == ([], 1)


def test_a_toll_called_plaza_is_also_a_toll():
    [toll], _ = read_tolls([invoice(concept="SERVICIO PLAZA NORTE de el dia 3 de diciembre placa: AAA111 CATEGORIA A")])
    assert (toll.booth, toll.plate) == ("PLAZA NORTE", "AAA111")


def test_other_invoices_are_ignored():
    assert read_tolls([invoice(concept="DIESEL")]) == ([], [])


def test_the_difference_only_uses_days_with_both():
    result = compare(
        [trip(3, 18_000), trip(3, 18_000), trip(4, 54_000)],
        [invoice(3), invoice(3, total=17_400), invoice(6)])
    [vehicle] = result["vehicles"]
    assert vehicle == {"plate": "AAA111", "noted": 90_000, "passes": 3, "billed": 49_600,
                       "difference": -2_500, "days": 1, "review_days": 1}
    assert [row["difference"] for row in result["days"]] == [-2_500, None, None]


@pytest.mark.parametrize("count, state, difference", [
    (1, "compared", -1_900), (2, "fewer", None), (0, "more", None), (None, "compared", -1_900)])
def test_a_different_number_of_passes_is_not_a_saving(count, state, difference):
    [row] = compare([trip(3, 18_000, count=count)], [invoice(3)])["days"]
    assert (row["state"], row["difference"]) == (state, difference)


def test_a_vehicle_without_trips_is_included():
    [vehicle] = compare([], [invoice(plate="zzz999")])["vehicles"]
    assert (vehicle["plate"], vehicle["noted"], vehicle["billed"], vehicle["difference"]) == ("ZZZ999", 0, 16_100, None)


def test_unknown_tolls_and_other_months_do_not_count():
    assert compare([trip(3, None), trip(4, 0)], [invoice(3, issued=date(2025, 12, 3))])["days"] == []
