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

from settlement.invoices import Invoice
from settlement.records import TABS, keep_columns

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
    read_rows: Callable[[], list[list[str]]]  # the trips
    read_tabs: Callable[[], dict[str, list[list[str]]]]  # every other tab that exists
    # Saves invoices in a sheet and returns how many rows were new. None: not set up.
    save_to_sheet: Callable[[list[Invoice]], dict[str, int]] | None = None
    other_plates: tuple[str, ...] = ()  # vehicles without trips whose invoices matter


def google_request(
    session, spreadsheet_id: str, rest: str, problems: dict[int, str] = PROBLEMS, body: dict | None = None,
) -> dict:
    """Ask for something or, with a body, send it."""
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{quote(spreadsheet_id, safe='')}{rest}"
    try:
        response = session.get(url, timeout=20) if body is None else session.post(url, json=body, timeout=20)
    except GoogleAuthError as error:
        raise SourceError(
            "Google no aceptó la clave o no se pudo conectar: revisa credentials.json e Internet"
        ) from error
    except requests.RequestException as error:
        raise SourceError("No se pudo conectar con Google: revisa tu conexión a Internet") from error
    if not response.ok:
        status = response.status_code
        raise SourceError(problems.get(status, f"Google respondió con un error ({status})"))
    return response.json()


def google_rows(session, spreadsheet_id: str, sheet_name: str) -> list[list[str]]:
    """Read every cell of one sheet as it is displayed."""
    cells = quote(f"'{sheet_name}'", safe="")
    return google_request(session, spreadsheet_id, f"/values/{cells}").get("values", [])


def google_tabs(session, spreadsheet_id: str) -> dict[str, list[list[str]]]:
    """Read the known tabs that exist, keeping only the columns the app uses."""
    sheets = google_request(session, spreadsheet_id, "?fields=sheets.properties.title").get("sheets", [])
    names = [name for name in TABS if name in {sheet["properties"]["title"] for sheet in sheets}]
    tabs = {name: keep_columns(google_rows(session, spreadsheet_id, name), TABS[name][2]) for name in names}
    return {name: rows for name, rows in tabs.items() if rows}


def _demo_rows() -> list[list[str]]:
    with (DATA / "demo" / "sheet.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.reader(file))


def saved_tabs(folder: Path) -> dict[str, list[list[str]]]:
    """The tabs as they were the last time they were read."""
    path = folder / "tabs.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _private_source(folder: Path) -> Source:
    path = folder / "settings.json"
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
        spreadsheet_id = settings["spreadsheet_id"]
        sheet_name = settings["sheet_name"]
        lunch = settings["lunch_per_day"]
        invoices_id = settings.get("invoices_spreadsheet_id")
        other_plates = settings.get("other_plates", [])
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SourceError(f"Falta {path} o no es válido. Mira docs/google-sheets.md") from error
    if not isinstance(other_plates, list) or not all(isinstance(p, str) for p in other_plates):
        raise SourceError("«other_plates» debe ser una lista de placas entre comillas")
    if type(lunch) is not int or lunch < 0:
        raise SourceError("«lunch_per_day» debe ser un número entero de pesos")

    def google(read: Callable, *values, sheet: str = spreadsheet_id, scopes: list[str] = READ_ONLY):
        key = folder / "credentials.json"
        if not key.exists():
            raise SourceError(f"Falta la clave de Google: {key}. Mira docs/google-sheets.md")
        try:
            credentials = Credentials.from_service_account_file(key, scopes=scopes)
        except (OSError, ValueError, GoogleAuthError) as error:
            raise SourceError("credentials.json no es una clave de cuenta de servicio") from error
        with AuthorizedSession(credentials) as session:
            return read(session, sheet, *values)

    def save_to_sheet(invoices: list[Invoice]) -> dict[str, int]:
        from web.invoice_sheet import WRITE, save  # it uses this module
        return google(save, invoices, sheet=invoices_id, scopes=WRITE)

    return Source(
        demo=False, folder=folder, lunch_per_day=lunch,
        read_rows=lambda: google(google_rows, sheet_name),
        read_tabs=lambda: google(google_tabs),
        save_to_sheet=save_to_sheet if invoices_id else None,
        other_plates=tuple(other_plates),
    )


def load_source(mode: str, private_folder: Path = DATA / "private") -> Source:
    """The demo unless private data is asked for by name."""
    if mode == "demo":
        folder = DATA / "demo"
        return Source(True, folder, DEMO_LUNCH_PER_DAY, _demo_rows, lambda: saved_tabs(folder))
    if mode == "private":
        return _private_source(private_folder)
    raise SourceError(f"TRIP_DATA debe ser «demo» o «private», no «{mode}»")
