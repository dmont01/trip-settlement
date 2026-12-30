"""Create fictional demo data. Same seed, same files.

- rates.csv: driver rates.
- trips.csv: what the dashboard shows when it starts.
- sheet.csv: a fictional trip spreadsheet with newer data, read by the update button.
"""

import csv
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
            })
        day += timedelta(days=1)
    return trips


def hide_amounts(trip: dict, since: date) -> dict:
    if trip["trip_date"] < since:
        return trip
    return trip | {"gross": "", "fuel": "", "tolls": ""}


def money(amount) -> str:
    return "" if amount == "" else f"${amount:,}"


def write(name: str, rows: list) -> None:
    with (OUTPUT / name).open("w", encoding="utf-8", newline="") as file:
        csv.writer(file, lineterminator="\n").writerows(rows)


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
            ["", *(trip[key] for key in texts), *(money(trip[key]) for key in amounts)]
            for trip in latest
        ),
        *(
            ["", f"T-{len(trips) + i:04}", SHEET_END, "", "", "", "", "", "", "", "", "$0", ""]
            for i in range(1, EMPTY_TEMPLATES + 1)
        ),
    ])


if __name__ == "__main__":
    main()
