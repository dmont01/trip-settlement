"""Trial: ask the GPS platform for one truck's kilometers on one day.

    .venv\\Scripts\\python -m scripts.check_gps_mileage camion-1 2026-12-30

The account, secret key and device number of each truck are in
data/private/gps.json, which is never uploaded. This API can also send orders to the trucks, such as cutting the
fuel, so the script only knows two addresses: log in and read the mileage.
Messages are in Spanish because the user reads them.
"""

import hashlib
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

SETTINGS = Path(__file__).resolve().parent.parent / "data" / "private" / "gps.json"
COLOMBIA = timezone(timedelta(hours=-5))
LOGIN = "/api/auth"
MILEAGE = "/api/device/miles"


class GpsError(Exception):
    """The mileage could not be read. The message never includes the key."""


def read_truck(path: Path, name: str) -> dict:
    """Host, account, key and device of one truck. Each truck has its own account."""
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
        trucks = settings["trucks"]
        names = ", ".join(trucks)
        truck = {"host": settings["host"], **trucks[name]} if name in trucks else None
    except (OSError, ValueError, KeyError, TypeError):
        # "from None": the original error could show part of the file.
        raise GpsError("Falta data/private/gps.json o no está bien escrito.") from None
    if truck is None:
        raise GpsError(f"«{name}» no está en gps.json. Hay: {names}")
    for field in ("host", "account", "secret_key", "imei"):
        value = truck.get(field)
        if not isinstance(value, str) or not value.strip():
            raise GpsError(f"Falta «{field}» de {name} en data/private/gps.json.")
    return truck


def sign(secret_key: str, now: int) -> str:
    """The signature the platform asks for: md5(md5(key) + time)."""
    def md5(text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()

    return md5(md5(secret_key) + str(now))


def day_limits(day: date) -> tuple[int, int]:
    """First and last second of the day in Colombia, as Unix timestamps."""
    start = int(datetime(day.year, day.month, day.day, tzinfo=COLOMBIA).timestamp())
    return start, start + 24 * 60 * 60 - 1


def _answer(send, url: str, **options) -> dict:
    try:
        # Without redirects, the credentials never travel to another address.
        response = send(url, timeout=20, allow_redirects=False, **options)
        data = response.json() if response.status_code == 200 else None
    except requests.RequestException:
        raise GpsError("No se pudo leer la respuesta del GPS: revisa tu Internet.") from None
    if not isinstance(data, dict):
        raise GpsError(f"El GPS respondió con un error ({response.status_code}).")
    return data


def _reason(data: dict, private: list[str]) -> str:
    """The platform's code and explanation, with the private values covered."""
    text = str(data.get("result") or data.get("message") or "sin explicación")
    for value in private:
        text = text.replace(value, "***")
    return f"código {data.get('code')}: {text[:200]}"


def get_token(session, truck: dict, now: int) -> str:
    data = _answer(session.post, f"https://{truck['host']}{LOGIN}", json={
        "appid": truck["account"],
        "time": now,
        "signature": sign(truck["secret_key"], now),
    })
    if data.get("code") != 0 or not data.get("accessToken"):
        reason = _reason(data, [truck["secret_key"], truck["account"]])
        raise GpsError(f"El GPS no aceptó la cuenta o la clave ({reason}).")
    return data["accessToken"]


def get_mileage(session, truck: dict, token: str, day: date) -> tuple[float, int]:
    """Kilometers and running seconds of one truck on one day."""
    start, end = day_limits(day)
    data = _answer(
        session.get,
        f"https://{truck['host']}{MILEAGE}",
        params={"imei": truck["imei"], "startTime": start, "endTime": end},
        headers={"accessToken": token},
    )
    if data.get("code") != 0:
        reason = _reason(data, [truck["secret_key"], truck["account"], truck["imei"], token])
        raise GpsError(f"El GPS no entregó el kilometraje ({reason}).")
    # The platform omits empty fields: a missing distance is unknown, not zero.
    if data.get("miles") is None:
        raise GpsError("El GPS respondió sin kilómetros para ese día.")
    return data["miles"], data.get("runTime") or 0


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
