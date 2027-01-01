"""Create fictional demo data. Same seed, same files.

- rates.csv: driver rates.
- trips.csv: what the dashboard shows when it starts.
- sheet.csv: a fictional trip spreadsheet with newer data, read by the update button.
- tabs.json: the other tabs: expenses, fuel, credits, documents and family.
- mileage.csv: kilometers per day, as the GPS would give them.
- invoices.json: electronic invoices of tolls, to compare with those of the trips.
- factura-ejemplo.xml: an electronic invoice to try the upload.
"""

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "demo"
START, END = date(2026, 9, 1), date(2026, 12, 15)
SHEET_END = date(2026, 12, 29)
PENDING_FROM = date(2026, 12, 14)  # in trips.csv, the last amounts are not known yet
SHEET_PENDING_FROM = date(2026, 12, 29)

DRIVERS = [
    ("Andrés Peña", "DEMO-01"),
    ("Camila Rojas", "DEMO-02"),
    ("Julián Mora", "DEMO-03"),
    ("Sara Quintero", "DEMO-04"),
]
RATES = [
    ("*", 50_000, "2026-01-01"),  # every driver without a rate of their own
    ("*", 55_000, "2026-11-01"),
    ("Camila Rojas", 65_000, "2026-01-01"),
    ("Camila Rojas", 75_000, "2026-11-01"),
]
CLIENTS = ["Agro Valle", "Lácteos Sur", "Maderas Río", "Trasbordos"]
# origin, destination, gross, fuel, tolls
ROUTES = [
    ("Cali", "Pereira", 700_000, 130_000, 6),
    ("Buga", "Manizales", 780_000, 150_000, 6),
    ("Tuluá", "Armenia", 520_000, 100_000, 3),
    ("Palmira", "Popayán", 600_000, 120_000, 4),
    ("Buga", "Buga", 110_000, 30_000, 0),
]
TOLL_PRICE = 18_000
# Pay recorded on a few trips; the rest use the driver's rate.
SPECIAL_PAY = {"Popayán": 90_000, "Buga": 35_000}  # by destination: long and local

SHEET_HEADER = [
    "", "N° Viaje", "Fecha", "Placa", "Conductor", "Cliente", "Origen", "Destino",
    "Total Bruto", "Combustible", "Total Peajes", "Valor Cargue", "Pago Conductor",
    "Cant. Peajes",
]
EMPTY_TEMPLATES = 5  # unused rows at the end of the sheet, with only an id and a date


def make_trips() -> list[dict]:
    rng = random.Random(7)
    trips = []
    day = START
    while day <= SHEET_END:
        for name, plate in DRIVERS:
            if day.weekday() == 6 or rng.random() > 0.42:
                continue
            number = len(trips) + 1
            origin, destination, gross, fuel, tolls = rng.choice(ROUTES)
            client = "Trasbordos" if origin == destination else rng.choice(CLIENTS[:3])
            trips.append({
                "trip_id": f"T-{number:04}", "trip_date": day, "plate": plate,
                "driver_id": name, "driver_name": name, "client": client,
                "origin": origin, "destination": destination,
                "gross": gross + rng.randrange(-4, 5) * 10_000,
                "fuel": fuel + rng.randrange(-2, 3) * 5_000,
                "tolls": tolls * TOLL_PRICE,
                "loading": rng.choice([0, 0, 0, 40_000]),
                "driver_pay": SPECIAL_PAY.get(destination, "") if number % 5 == 0 else "",
                "toll_count": tolls,
            })
        day += timedelta(days=1)
    return trips


def hide_amounts(trip: dict, since: date) -> dict:
    if trip["trip_date"] < since:
        return trip
    return trip | {"gross": "", "fuel": "", "tolls": "", "toll_count": ""}


def money(amount) -> str:
    return "" if amount == "" else f"${amount:,}"


def write(name: str, rows: list) -> None:
    with (OUTPUT / name).open("w", encoding="utf-8", newline="") as file:
        csv.writer(file, lineterminator="\n").writerows(rows)


def make_mileage(trips: list[dict]) -> list[tuple]:
    """Two vehicles have GPS. A day without trips is a real zero, not a gap."""
    rng = random.Random(11)
    rows, day = [], START
    while day <= SHEET_END:
        for _, plate in DRIVERS[:2]:
            count = sum(t["trip_date"] == day and t["plate"] == plate for t in trips)
            rows.append((day, plate, count * rng.randrange(180_000, 330_000)))
        day += timedelta(days=1)
    return rows


def make_fills(mileage: list[tuple]) -> list[list]:
    """Fill up every other Saturday with what the vehicle used since the last time."""
    rng = random.Random(13)
    rows, used = [], {}
    for day, plate, meters in mileage:
        if day.weekday() == 5 and day.isocalendar().week % 2 == 0:
            gallons = used.get(plate, 0) * 1000 // rng.randrange(17_500, 20_500) or 9_000
            price = 11_050
            rows.append([day, plate, f"{gallons // 1000}.{gallons % 1000:03}", money(price),
                         money(gallons * price // 1000), "Sí"])
            used[plate] = 0
        used[plate] = used.get(plate, 0) + meters
    return rows


BOOTHS = [("NORTE", 16_100), ("CENTRO", 17_400), ("SUR", 17_400)]


def make_toll_invoices(trips: list[dict]) -> list[dict]:
    """Two vehicles get an invoice each time they go through a toll; so does a private car."""
    passes = [
        (trip["trip_date"], trip["plate"])
        for trip in trips
        if trip["trip_date"] >= date(2026, 11, 16) and trip["plate"] in ("DEMO-01", "DEMO-02")
        for _ in range((trip["tolls"] or 0) // TOLL_PRICE)
    ] + [(date(2026, 12, 6), "DEMO-09")] * 2
    invoices = []
    for number, (day, plate) in enumerate(passes, 1):
        booth, price = BOOTHS[number % len(BOOTHS)]
        month = ("noviembre", "diciembre")[day.month - 11]
        invoices.append({
            "key": f"peaje-ficticio-{number:04}", "number": f"PD-{number:04}", "issued_on": day,
            "supplier": "Peajes Demo", "total": price, "plate": plate, "gallons": 0,
            "concept": f"SERVICIO PEAJE {booth} de el dia {day.day} de {month} placa: {plate} CATEGORIA B2",
        })
    return invoices


def make_tabs(mileage: list[tuple]) -> dict[str, list]:
    return {
        "Gastos Vehículos": [
            ["Fecha Pago", "Placa", "Tipo", "Descripción", "Proveedor", "Valor", "Estado", "Factura"],
            ["2026-10-05", "DEMO-01", "Seguro", "SOAT", "Seguros Demo", "$980,000", "Pagado", "F-101"],
            ["2026-11-12", "DEMO-02", "Mantenimiento", "Cambio de aceite", "Taller Demo", "$320,000", "Pagado", "F-118"],
            ["2026-12-03", "DEMO-01", "Repuestos", "Filtros", "Repuestos Demo", "$145,000", "Pagado", "F-130"],
            ["2026-12-09", "DEMO-03", "GPS", "Mensualidad", "GPS Demo", "$45,000", "Pagado", ""],
            ["2026-12-18", "DEMO-04", "Mantenimiento", "Frenos", "Taller Demo", "$410,000", "Pagado", "F-142"],
            ["2026-12-28", "DEMO-02", "Lavado", "Lavado general", "Lavadero Demo", "$60,000", "Pendiente", ""],
        ],
        "Control Combustible": [
            ["Fecha", "Placa", "Galones", "Precio / Galón", "Valor Tanqueado", "Tanque Lleno"],
            *make_fills(mileage),
        ],
        "Créditos": [
            ["N° Crédito", "Fecha", "Entidad", "Concepto", "Placa", "Valor Financiado",
             "N° Cuotas", "Valor Cuota", "Primer Vencimiento"],
            ["CR-01", "2026-10-05", "Financiera Demo", "SOAT a cuotas", "DEMO-01", "$980,000", "4", "$265,000", "2026-11-05"],
            ["CR-02", "2026-12-10", "Financiera Demo", "Llantas", "DEMO-03", "$1,600,000", "6", "$295,000", "2027-01-10"],
        ],
        "Pagos Créditos": [
            ["Fecha Pago", "N° Crédito", "Valor Pagado"],
            ["2026-11-05", "CR-01", "$265,000"],
            ["2026-12-04", "CR-01", "$265,000"],
        ],
        "Vehículos": [
            ["Placa", "Vencimiento SOAT", "Vencimiento Tecnicomecánica", "Estado"],
            ["DEMO-01", "2027-10-05", "2027-08-20", "Activo"],
            ["DEMO-02", "2027-01-15", "2027-06-11", "Activo"],
            ["DEMO-03", "2027-09-30", "2026-12-20", "Activo"],
            ["DEMO-04", "2027-11-02", "2027-10-14", "Activo"],
        ],
        "Conductores": [
            ["Nombre Conductor", "Vencimiento ARL"],
            *([name, f"2027-{month:02}-28"] for (name, _), month in zip(DRIVERS, (1, 5, 7, 9))),
        ],
        "Familia y Personal": [
            ["Fecha", "Grupo", "Persona", "Concepto", "Valor"],
            ["2026-12-05", "Familia", "Persona A", "Aporte mensual", "$300,000"],
            ["2026-12-20", "Personal", "Persona B", "Mercado", "$120,000"],
        ],
    }


INVOICE = """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:ID>EDS-1001</cbc:ID>
  <cbc:UUID>factura-ficticia-0001</cbc:UUID>
  <cbc:IssueDate>2026-12-28</cbc:IssueDate>
  <cbc:Note>Placa: DEMO-01</cbc:Note>
  <cac:AccountingSupplierParty><cac:Party><cac:PartyTaxScheme>
    <cbc:RegistrationName>Estación Demo</cbc:RegistrationName>
  </cac:PartyTaxScheme></cac:Party></cac:AccountingSupplierParty>
  <cac:LegalMonetaryTotal><cbc:PayableAmount currencyID="COP">110500.00</cbc:PayableAmount></cac:LegalMonetaryTotal>
  <cac:InvoiceLine>
    <cbc:InvoicedQuantity unitCode="GLL">10.000</cbc:InvoicedQuantity>
    <cac:Item><cbc:Description>Diésel corriente</cbc:Description></cac:Item>
  </cac:InvoiceLine>
</Invoice>
"""


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    trips = make_trips()

    write("rates.csv", [("driver_id", "amount", "valid_from"), *RATES])

    first = [hide_amounts(trip, PENDING_FROM) for trip in trips if trip["trip_date"] <= END]
    write("trips.csv", [list(trips[0]), *(list(trip.values()) for trip in first)])

    texts = ["trip_id", "trip_date", "plate", "driver_name", "client", "origin", "destination"]
    amounts = ["gross", "fuel", "tolls", "loading", "driver_pay"]
    latest = [hide_amounts(trip, SHEET_PENDING_FROM) for trip in trips]
    write("sheet.csv", [
        [],
        ["", "REGISTRO DE VIAJES (DATOS FICTICIOS)"],
        [],
        SHEET_HEADER,
        *(
            ["", *(trip[key] for key in texts), *(money(trip[key]) for key in amounts), trip["toll_count"]]
            for trip in latest
        ),
        *(
            ["", f"T-{len(trips) + i:04}", SHEET_END, "", "", "", "", "", "", "", "", "$0", "", ""]
            for i in range(1, EMPTY_TEMPLATES + 1)
        ),
    ])

    mileage = make_mileage(trips)
    write("mileage.csv", [("day", "plate", "meters"), *mileage])
    tabs = json.dumps(make_tabs(mileage), ensure_ascii=False, indent=1, default=str)
    (OUTPUT / "tabs.json").write_text(tabs + "\n", encoding="utf-8", newline="\n")
    tolls = json.dumps(make_toll_invoices(trips), ensure_ascii=False, indent=1, default=str)
    (OUTPUT / "invoices.json").write_text(tolls + "\n", encoding="utf-8", newline="\n")
    (OUTPUT / "factura-ejemplo.xml").write_text(INVOICE, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
