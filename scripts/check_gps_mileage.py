"""Ask the GPS platform for one truck's kilometers on one day, to compare by hand.

    .venv\\Scripts\\python -m scripts.check_gps_mileage camion-1 2026-12-30
"""

import sys
import time
from datetime import date
from pathlib import Path

import requests

from web.gps import GpsError, get_mileage, get_token, read_truck

SETTINGS = Path(__file__).resolve().parent.parent / "data" / "private" / "gps.json"


def main(arguments: list[str]) -> int:
    # The explanation may be in Chinese, which some terminals cannot print.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        if len(arguments) != 2:
            raise GpsError("Indica el camión y la fecha, por ejemplo: camion-1 2026-12-30")
        name, text = arguments
        try:
            day = date.fromisoformat(text)
        except ValueError:
            raise GpsError("La fecha debe ser año-mes-día, por ejemplo 2026-12-30") from None
        truck = read_truck(SETTINGS, name)
        with requests.Session() as session:
            token = get_token(session, truck, int(time.time()))
            kilometers, seconds = get_mileage(session, truck, token, day)
    except GpsError as error:
        print(error)
        return 1
    print(f"{name}, {day}: {kilometers} km, {seconds // 3600} h {seconds % 3600 // 60} min en marcha")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
