"""Kilometers per day from the GPS platform (IOP GPS).

Each truck has its own account, secret key and device number in gps.json, which is
never uploaded. This API can also send orders to the trucks, such as cutting the
fuel, so this module only knows two addresses: log in and read the mileage.
Messages are in Spanish because the user reads them.
"""

import csv
import hashlib
import json
import time
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

from settlement.fuel import DayMileage

COLOMBIA = timezone(timedelta(hours=-5))
LOGIN = "/api/auth"
MILEAGE = "/api/device/miles"
HISTORY_DAYS = 270  # the platform keeps about nine months
PAUSE = 0.12  # seconds; the platform allows 10 requests per second


class GpsError(Exception):
    """The mileage could not be read. The message never includes the key."""


class NoDistance(GpsError):
    """The platform answered, but without a distance: unknown, not zero."""


def _settings(path: Path) -> dict:
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(settings["host"], str) and all(isinstance(t, dict) for t in settings["trucks"].values()):
            return settings
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass  # The original error could show part of the file.
    raise GpsError("Falta data/private/gps.json o no está bien escrito.")


def truck_names(path: Path) -> list[str]:
    return list(_settings(path)["trucks"])


def read_truck(path: Path, name: str) -> dict:
    """Host, account, key and device of one truck. Each truck has its own account."""
    settings = _settings(path)
    if name not in settings["trucks"]:
        raise GpsError(f"«{name}» no está en gps.json. Hay: {', '.join(settings['trucks'])}")
    truck = {"host": settings["host"], **settings["trucks"][name]}
    for field in ("host", "account", "secret_key", "imei"):
        value = truck.get(field)
        if not isinstance(value, str) or not value.strip():
            raise GpsError(f"Falta «{field}» de {name} en data/private/gps.json.")
    return truck


def plate_of(truck: dict, name: str, plates: Iterable[str]) -> str:
    """The plate written for the truck or, if there is none, its account or name."""
    known = {plate.upper(): plate for plate in plates}
    for value in (truck.get("plate"), truck["account"], name):
        if isinstance(value, str) and value.strip().upper() in known:
            return known[value.strip().upper()]
    raise GpsError(f"Añade «plate» con la placa de {name} en data/private/gps.json.")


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
        raise NoDistance("El GPS respondió sin kilómetros para ese día.")
    return data["miles"], data.get("runTime") or 0


def missing_days(known: list[DayMileage], plate: str, since: date, today: date) -> list[date]:
    """Finished days that are not saved yet. Today is left out: it is not over."""
    have = {item.day for item in known if item.plate == plate}
    first = max(since, today - timedelta(days=HISTORY_DAYS))
    days = (first + timedelta(days=n) for n in range((today - first).days))
    return [day for day in days if day not in have]


def fetch_missing(
    path: Path, known: list[DayMileage], plates: Iterable[str], since: date, today: date,
    session_factory=requests.Session, pause: Callable[[float], None] = time.sleep,
) -> tuple[list[DayMileage], list[str]]:
    """Mileage of the missing days of every truck, and what could not be read.

    A problem with one truck does not stop the others.
    """
    plates = list(plates)
    found, problems = [], []
    for name in truck_names(path):
        try:
            truck = read_truck(path, name)
            plate = plate_of(truck, name, plates)
            days = missing_days(known + found, plate, since, today)
            if not days:
                continue
            empty = 0
            with session_factory() as session:
                token = get_token(session, truck, int(time.time()))
                for day in days:
                    pause(PAUSE)
                    try:
                        kilometers, _ = get_mileage(session, truck, token, day)
                    except NoDistance:
                        empty += 1
                        continue
                    found.append(DayMileage(day, plate, round(kilometers * 1000)))
            if empty:
                problems.append(f"{plate}: el GPS no tiene datos de {empty} días.")
        except GpsError as error:
            problems.append(f"{name}: {error}")
    return found, problems


def load_mileage(path: Path) -> list[DayMileage]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return [
            DayMileage(date.fromisoformat(row["day"]), row["plate"], int(row["meters"]))
            for row in csv.DictReader(file)
        ]


def save_mileage(path: Path, mileage: Iterable[DayMileage]) -> None:
    """Write the file again. A failure keeps the old one."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["day", "plate", "meters"])
        writer.writerows((i.day, i.plate, i.meters) for i in sorted(mileage, key=lambda i: (i.day, i.plate)))
    temporary.replace(path)
