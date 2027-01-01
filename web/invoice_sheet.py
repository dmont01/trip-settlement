"""Save the invoices in Google Sheets. This is the only place where the app writes there.

It only adds rows at the end of one tab: it never changes or deletes what is written.
"""

from collections.abc import Iterable
from datetime import date
from urllib.parse import quote

from settlement.invoices import Invoice
from web.source import SourceError, google_request

WRITE = ["https://www.googleapis.com/auth/spreadsheets"]
TAB = "Facturas"
COLUMNS = ["Fecha", "N° Factura", "Proveedor", "Concepto", "Placa", "Galones", "Total", "CUFE"]
PROBLEMS = {
    400: f"Google no encontró la pestaña «{TAB}» en el archivo de facturas",
    403: "Google no dejó escribir: comparte el archivo de facturas como Editor "
         "con el correo de la cuenta de servicio",
    404: "Google no encontró el archivo: revisa «invoices_spreadsheet_id» en settings.json",
}


def _row(invoice: Invoice) -> list:
    day = (invoice.issued_on - date(1899, 12, 30)).days  # how a sheet stores a date
    return [day, invoice.number, invoice.supplier, invoice.concept, invoice.plate,
            invoice.gallons / 1000 if invoice.gallons else "", invoice.total, invoice.key]


def add_missing(session, spreadsheet_id: str, invoices: Iterable[Invoice]) -> int:
    """Add the invoices that the tab does not have yet. Returns how many."""
    tab = quote(f"'{TAB}'", safe="")
    rows = google_request(session, spreadsheet_id, f"/values/{tab}!A:H", PROBLEMS).get("values", [])
    if rows and rows[0] != COLUMNS:
        raise SourceError(f"La primera fila de «{TAB}» debe tener estos títulos: {', '.join(COLUMNS)}")
    known = {row[7] for row in rows if len(row) > 7}
    missing = sorted((i for i in invoices if i.key not in known), key=lambda i: i.issued_on)
    if missing:
        # RAW: a text from an invoice that starts with "=" stays a text, not a formula.
        google_request(
            session, spreadsheet_id,
            f"/values/{tab}!A1:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS",
            PROBLEMS, {"values": ([] if rows else [COLUMNS]) + [_row(i) for i in missing]})
    return len(missing)
