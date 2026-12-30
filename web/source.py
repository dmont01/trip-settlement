"""Where the trips come from: the fictional demo or the private Google Sheet.

Messages are in Spanish because the dashboard shows them to the user.
"""

import csv
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import requests
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.service_account import Credentials

DATA = Path(__file__).resolve().parent.parent / "data"
DEMO_LUNCH_PER_DAY = 15_000  # fictional; whole pesos per driver and worked day
READ_ONLY = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
PROBLEMS = {
    400: "Google no encontró la pestaña: revisa «sheet_name» en settings.json",
    403: "Google no dio permiso: comprueba que la hoja esté compartida como Lector "
         "con el correo de la cuenta de servicio y que Google Sheets API esté habilitada",
    404: "Google no encontró la hoja: revisa «spreadsheet_id» en settings.json",
}


class SourceError(Exception):
    """The data could not be read. The message never includes the key."""


@dataclass(frozen=True)
class Source:
    demo: bool
    folder: Path  # holds rates.csv and trips.csv
    lunch_per_day: int
    read_rows: Callable[[], list[list[str]]]


def google_rows(session, spreadsheet_id: str, sheet_name: str) -> list[list[str]]:
    """Read every cell of one sheet as it is displayed."""
    cells = quote(f"'{sheet_name}'", safe="")
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{quote(spreadsheet_id, safe='')}/values/{cells}"
    try:
        response = session.get(url, timeout=20)
    except GoogleAuthError as error:
        raise SourceError(
            "Google no aceptó la clave o no se pudo conectar: revisa credentials.json e Internet"
        ) from error
    except requests.RequestException as error:
        raise SourceError("No se pudo conectar con Google: revisa tu conexión a Internet") from error
    if not response.ok:
        status = response.status_code
        raise SourceError(PROBLEMS.get(status, f"Google respondió con un error ({status})"))
    return response.json().get("values", [])


def _demo_rows() -> list[list[str]]:
    with (DATA / "demo" / "sheet.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.reader(file))


def _private_source(folder: Path) -> Source:
    path = folder / "settings.json"
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
        spreadsheet_id = settings["spreadsheet_id"]
        sheet_name = settings["sheet_name"]
        lunch = settings["lunch_per_day"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SourceError(f"Falta {path} o no es válido. Mira docs/google-sheets.md") from error
    if type(lunch) is not int or lunch < 0:
        raise SourceError("«lunch_per_day» debe ser un número entero de pesos")

    def read_rows() -> list[list[str]]:
        key = folder / "credentials.json"
        if not key.exists():
            raise SourceError(f"Falta la clave de Google: {key}. Mira docs/google-sheets.md")
        try:
            credentials = Credentials.from_service_account_file(key, scopes=READ_ONLY)
        except (OSError, ValueError, GoogleAuthError) as error:
            raise SourceError("credentials.json no es una clave de cuenta de servicio") from error
        with AuthorizedSession(credentials) as session:
            return google_rows(session, spreadsheet_id, sheet_name)

    return Source(demo=False, folder=folder, lunch_per_day=lunch, read_rows=read_rows)


def load_source(mode: str, private_folder: Path = DATA / "private") -> Source:
    """The demo unless private data is asked for by name."""
    if mode == "demo":
        return Source(True, DATA / "demo", DEMO_LUNCH_PER_DAY, _demo_rows)
    if mode == "private":
        return _private_source(private_folder)
    raise SourceError(f"TRIP_DATA debe ser «demo» o «private», no «{mode}»")
