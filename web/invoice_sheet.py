"""Save invoices and tolls in Google Sheets. Only here does the app write in Google.

It only adds rows at the end of two tabs: it never changes or deletes what is written.
"""

from collections.abc import Iterable
from datetime import date
from urllib.parse import quote

from settlement.invoices import Invoice
from settlement.tolls import read_tolls
from web.source import SourceError, google_request

WRITE = ["https://www.googleapis.com/auth/spreadsheets"]
# The last column says which rows are already there.
INVOICES = "Facturas", ["Fecha", "N° Factura", "Proveedor", "Concepto", "Placa", "Galones", "Total", "CUFE"]
TOLLS = "Peajes", ["Fecha", "Placa", "Peaje", "Categoría", "Valor", "N° Factura", "CUFE"]
PROBLEMS = {
    400: "Google no encontró la pestaña «Facturas» o «Peajes» en el archivo de facturas",
    403: "Google no dejó escribir: comparte el archivo de facturas como Editor "
         "con el correo de la cuenta de servicio",
    404: "Google no encontró el archivo: revisa «invoices_spreadsheet_id» en settings.json",
}


def _day(day: date) -> int:
    return (day - date(1899, 12, 30)).days  # how a sheet stores a date


def _add_missing(session, spreadsheet_id: str, target: tuple[str, list[str]], new: Iterable[list]) -> int:
    name, columns = target
    tab = quote(f"'{name}'", safe="")
    rows = google_request(session, spreadsheet_id, f"/values/{tab}!A:H", PROBLEMS).get("values", [])
    if rows and rows[0] != columns:
        raise SourceError(f"La primera fila de «{name}» debe tener estos títulos: {', '.join(columns)}")
    last = len(columns) - 1
    known = {row[last] for row in rows if len(row) > last}
    missing = sorted((row for row in new if row[last] not in known), key=lambda row: row[0])
    if missing:
        # OVERWRITE fills the empty rows after the last one, which already have their format.
        # RAW: a text from an invoice that starts with "=" stays a text, not a formula.
        google_request(
            session, spreadsheet_id,
            f"/values/{tab}!A1:append?valueInputOption=RAW&insertDataOption=OVERWRITE",
            PROBLEMS, {"values": ([] if rows else [columns]) + missing})
    return len(missing)


def save(session, spreadsheet_id: str, invoices: list[Invoice]) -> dict[str, int]:
    """Add what the two tabs do not have yet. Returns how many rows each one got."""
    tolls, _ = read_tolls(invoices)
    return {
        "invoices": _add_missing(session, spreadsheet_id, INVOICES, [
            [_day(i.issued_on), i.number, i.supplier, i.concept, i.plate,
             i.gallons / 1000 if i.gallons else "", i.total, i.key] for i in invoices]),
        "tolls": _add_missing(session, spreadsheet_id, TOLLS, [
            [_day(t.day), t.plate, t.booth, t.category, t.amount, t.number, t.key] for t in tolls]),
    }
