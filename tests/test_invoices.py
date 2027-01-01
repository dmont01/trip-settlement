import io
import zipfile
from datetime import date
from pathlib import Path

import pytest

from settlement.fuel import Fill
from settlement.invoices import Invoice, InvoiceError, billed_by_vehicle, fills_with_invoices, read_invoice

XML = (Path(__file__).parent.parent / "data/demo/factura-ejemplo.xml").read_text(encoding="utf-8")
PLATES = ["DEMO-01", "DEMO-02"]


def zipped(**files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as file:
        for name, content in files.items():
            file.writestr(name.replace("_", "."), content)
    return buffer.getvalue()


def wrapped(xml):
    return f"""<AttachedDocument xmlns="urn:oasis:names:specification:ubl:schema:xsd:AttachedDocument-2"
      xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
      xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
      <cac:Attachment><cac:ExternalReference><cbc:Description><![CDATA[{xml}]]></cbc:Description>
      </cac:ExternalReference></cac:Attachment></AttachedDocument>"""


@pytest.mark.parametrize("content", [
    XML.encode(), wrapped(XML).encode(), zipped(a_xml=wrapped(XML), a_pdf="%PDF"),
    wrapped("\n\t\t" + XML).encode(),  # some suppliers leave spaces before the invoice
])
def test_reads_an_invoice_however_it_is_packed(content):
    invoice = read_invoice(content, PLATES)
    assert (invoice.number, invoice.supplier, invoice.issued_on) == ("EDS-1001", "Estación Demo", date(2026, 12, 28))
    assert (invoice.total, invoice.plate, invoice.gallons) == (110_500, "DEMO-01", 10_000)


@pytest.mark.parametrize("unit, gallons", [("GLL", 10_000), ("1G", 10_000), ("LTR", 0)])
def test_only_units_known_to_be_gallons_are_added(unit, gallons):
    assert read_invoice(XML.replace("GLL", unit).encode(), PLATES).gallons == gallons


@pytest.mark.parametrize("product, gallons", [
    ("BIOACEM", 10_000), ("Diésel corriente", 10_000), ("Filtro de combustible", 0),
])
def test_a_generic_unit_is_gallons_only_when_the_product_is_fuel(product, gallons):
    xml = XML.replace("GLL", "94").replace("Diésel corriente", product)
    assert read_invoice(xml.encode(), PLATES).gallons == gallons


def test_the_plate_is_found_without_its_dash():
    assert read_invoice(XML.replace("DEMO-01", "demo 01").encode(), PLATES).plate == "DEMO-01"


def test_two_plates_leave_it_unassigned():
    assert read_invoice(XML.replace("DEMO-01", "DEMO-01 DEMO-02").encode(), PLATES).plate == ""


def test_other_products_have_no_gallons():
    assert read_invoice(XML.replace("Diésel corriente", "Pintura").encode(), PLATES).gallons == 0


@pytest.mark.parametrize("content", [
    b"", b"%PDF-1.7", b"PK broken", zipped(a_pdf="x"), zipped(a_xml=XML, b_xml=XML),
    XML.replace("<Invoice", "<CreditNote").replace("</Invoice>", "</CreditNote>").encode(),
    XML.replace("110500.00", "NaN").encode(), XML.replace("110500.00", "-5").encode(),
    XML.replace("2026-12-28", "28/12/2026").encode(),
    XML.replace("<cbc:UUID>factura-ficticia-0001</cbc:UUID>", "").encode(),
    b'<!DOCTYPE x [<!ENTITY a "b">]>' + XML.encode(), XML.encode("utf-16"),
])
def test_what_is_not_an_invoice_is_rejected(content):
    with pytest.raises(InvoiceError):
        read_invoice(content, PLATES)


def test_a_fuel_invoice_already_written_by_hand_is_not_counted_twice():
    invoice = read_invoice(XML.encode(), PLATES)
    by_hand = Fill(date(2026, 12, 28), "DEMO-01", 10_000, 11_050, 110_500, True)
    assert fills_with_invoices([by_hand], [invoice]) == [by_hand]
    assert len(fills_with_invoices([], [invoice])) == 1


@pytest.mark.parametrize("product, gallons", [
    ("BIODIESEL", 10_000), ("ACPM", 10_000), ("GALON VALVODIESEL 25W60", 0), ("Aceite diesel 15W40", 0)])
def test_engine_oil_is_not_fuel(product, gallons):
    assert read_invoice(XML.replace("Diésel corriente", product).encode(), PLATES).gallons == gallons


def test_the_total_of_each_vehicle_is_split_by_kind():
    def bill(concept, total, gallons=0, plate="A", day=5):
        return Invoice(concept, "1", date(2026, 12, day), "S", total, concept, plate, gallons)

    rows = billed_by_vehicle([
        bill("CORRIENTE", 100, 1_000), bill("SERVICIO PLAZA X", 20), bill("ACEITE", 7), bill("SIN PLACA", 9, plate=""),
        bill("VIEJA", 50, day=1), bill("FRENOS", 500, plate="B"),
    ], date(2026, 12, 2), date(2026, 12, 31))
    assert [row["plate"] for row in rows] == ["B", "A"]
    assert rows[1] == {"plate": "A", "invoices": 3, "fuel": 100, "tolls": 20, "other": 7, "total": 127}
