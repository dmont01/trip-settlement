"""Create fictional demo data. Same seed, same files."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "demo"
START, END = date(2026, 9, 1), date(2026, 12, 15)

DRIVERS = [
    ("DRV-001", "Andrés Peña", "DEMO-01"),
    ("DRV-002", "Camila Rojas", "DEMO-02"),
    ("DRV-003", "Julián Mora", "DEMO-03"),
    ("DRV-004", "Sara Quintero", "DEMO-04"),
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


def main() -> None:
    rng = random.Random(7)
    OUTPUT.mkdir(parents=True, exist_ok=True)

    with (OUTPUT / "rates.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["driver_id", "amount", "valid_from"])
        for driver_id, _, _ in DRIVERS:
            special = driver_id == "DRV-002"
            writer.writerow([driver_id, 65_000 if special else 50_000, "2026-01-01"])
            writer.writerow([driver_id, 75_000 if special else 55_000, "2026-11-01"])

    with (OUTPUT / "trips.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            "trip_id trip_date plate driver_id driver_name client origin "
            "destination gross fuel tolls loading".split()
        )
        number, day = 1, START
        while day <= END:
            for driver_id, name, plate in DRIVERS:
                if day.weekday() == 6 or rng.random() > 0.42:
                    continue
                origin, destination, gross, fuel, tolls = rng.choice(ROUTES)
                client = "Trasbordos" if origin == destination else rng.choice(CLIENTS[:3])
                writer.writerow([
                    f"T-{number:04}", day, plate, driver_id, name, client,
                    origin, destination,
                    gross + rng.randrange(-4, 5) * 10_000,
                    fuel + rng.randrange(-2, 3) * 5_000,
                    tolls * TOLL_PRICE,
                    rng.choice([0, 0, 0, 40_000]),
                ])
                number += 1
            day += timedelta(days=1)


if __name__ == "__main__":
    main()
