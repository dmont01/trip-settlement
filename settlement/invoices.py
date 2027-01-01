"""Read Colombian electronic invoices (DIAN, UBL 2.1). No web or file access here.

The supplier e-mails a .zip with a PDF and an XML. Only the XML is used: its fields
have names, so nothing has to be guessed.
"""

import io
import re
import zipfile
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from xml.etree import ElementTree

from settlement.fuel import Fill

MAX_XML = 5_000_000  # bytes once unzipped; a real invoice is far smaller
CAC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}"
CBC = "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}"
GALLONS = {"GLL", "1G"}  # the standard code and the one a fuel supplier uses
GENERIC_UNIT = "94"  # «unit»: gallons only if the product itself is fuel
FUEL = re.compile(r"\b(acpm|bioacem|(bio)?di[eé]sel|gasolina|combustible|corriente)\b", re.I)
OIL = re.compile(r"aceite|\d+w-?\d+", re.I)  # sold by the gallon, and some are «for diesel»
TOLL = re.compile(r"\bpeajes?\b|^servicio plaza ", re.I)  # some tolls are called «plaza»


class InvoiceError(ValueError):
    """The file is not an invoice that can be read."""


@dataclass(frozen=True)
class Invoice:
    key: str  # CUFE: unique in the whole country
    number: str
    issued_on: date
    supplier: str
    total: int  # whole pesos
    concept: str
    plate: str  # empty when the invoice does not mention one of our vehicles
    gallons: int  # thousandths; 0 when it is not fuel


def _xml_in(content: bytes) -> bytes:
    if not content.startswith(b"PK"):
        return content
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as file:
            names = [i for i in file.infolist() if i.filename.lower().endswith(".xml")]
            if len(names) != 1:
                raise InvoiceError(f"el .zip debe tener un solo XML y tiene {len(names)}")
            if names[0].file_size > MAX_XML:
                raise InvoiceError("el XML es demasiado grande")
            return file.read(names[0])
    except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError):
        raise InvoiceError("el .zip está dañado o tiene contraseña") from None


def _parse(content: bytes | str) -> ElementTree.Element:
    # Spaces before the XML are harmless, but the parser rejects them.
    data = (content.encode() if isinstance(content, str) else content).strip()
    # A DTD can make a tiny file expand without limit. Invoices never have one.
    if len(data) > MAX_XML or b"<!DOCTYPE" in data or b"<!ENTITY" in data or b"\0" in data:
        raise InvoiceError("el XML no es válido")
    try:
        return ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError, LookupError):
        raise InvoiceError("no es un XML válido") from None


def _decimal(value: str | None) -> Decimal:
    try:
        number = Decimal((value or "").strip())
    except InvalidOperation:
        raise InvoiceError("tiene un valor que no es un número") from None
    if not number.is_finite() or number < 0:
        raise InvoiceError("tiene un valor no válido")
    return number


def _whole(number: Decimal) -> int:
    return int(number.quantize(Decimal(1), ROUND_HALF_UP))


def read_invoice(content: bytes, plates: Iterable[str]) -> Invoice:
    """Read a .zip or .xml. Only the plates given are looked for in its texts."""
    root = _parse(_xml_in(content))
    if root.tag.endswith("}AttachedDocument"):
        # The invoice travels as text inside a wrapper with the DIAN's approval.
        root = _parse(root.findtext(f"{CAC}Attachment/{CAC}ExternalReference/{CBC}Description") or "")
    if not root.tag.endswith("}Invoice"):
        raise InvoiceError("no es una factura (puede ser una nota crédito)")

    def find(path: str) -> str:
        value = root.findtext(path)
        if not value or not value.strip():
            raise InvoiceError("le faltan datos obligatorios")
        return " ".join(value.split())

    party = root.find(f"{CAC}AccountingSupplierParty/{CAC}Party")
    names = [] if party is None else [
        party.findtext(f"{CAC}PartyTaxScheme/{CBC}RegistrationName"),
        party.findtext(f"{CAC}PartyLegalEntity/{CBC}RegistrationName"),
        party.findtext(f"{CAC}PartyName/{CBC}Name"),
    ]
    details, gallons = [], Decimal(0)
    for line in root.iter(f"{CAC}InvoiceLine"):
        detail = " ".join((line.findtext(f"{CAC}Item/{CBC}Description") or "").split())
        details.append(detail)
        quantity = line.find(f"{CBC}InvoicedQuantity")
        unit = None if quantity is None else quantity.get("unitCode")
        # match() looks only at the start, so a «filtro de combustible» is not fuel.
        if OIL.search(detail):
            continue
        if (unit in GALLONS and FUEL.search(detail)) or (unit == GENERIC_UNIT and FUEL.match(detail)):
            gallons += _decimal(quantity.text)
    try:
        issued_on = date.fromisoformat(find(f"{CBC}IssueDate"))
    except ValueError as error:
        raise error if isinstance(error, InvoiceError) else InvoiceError("la fecha no es válida")
    everything = re.sub(r"[\s-]", "", " ".join(root.itertext())).upper()
    mentioned = [plate for plate in plates if re.sub(r"[\s-]", "", plate).upper() in everything]
    return Invoice(
        key=find(f"{CBC}UUID"),
        number=find(f"{CBC}ID"),
        issued_on=issued_on,
        supplier=next((" ".join(name.split()) for name in names if name), "Sin nombre"),
        total=_whole(_decimal(find(f"{CAC}LegalMonetaryTotal/{CBC}PayableAmount"))),
        concept="; ".join(filter(None, details))[:200],
        plate=mentioned[0] if len(mentioned) == 1 else "",
        gallons=_whole(gallons * 1000),
    )


def billed_by_vehicle(invoices: Iterable[Invoice], start: date, end: date) -> list[dict]:
    """What the invoices of the period add up to for each vehicle. Only information.

    Part of it is already in the trips, as fuel and tolls, so it is never subtracted.
    """
    rows: dict[str, dict] = {}
    for invoice in invoices:
        if invoice.plate and start <= invoice.issued_on <= end:
            row = rows.setdefault(
                invoice.plate, {"plate": invoice.plate, "invoices": 0, "fuel": 0, "tolls": 0, "other": 0, "total": 0})
            toll = TOLL.search(invoice.concept)
            row["fuel" if invoice.gallons else "tolls" if toll else "other"] += invoice.total
            row["total"] += invoice.total
            row["invoices"] += 1
    return sorted(rows.values(), key=lambda row: (-row["total"], row["plate"]))


def fills_with_invoices(fills: list[Fill], invoices: Iterable[Invoice]) -> list[Fill]:
    """Add the fuel invoices that are not already written down by hand."""
    known = {(fill.plate, fill.filled_on, fill.amount) for fill in fills}
    return fills + [
        Fill(i.issued_on, i.plate, i.gallons, None, i.total)
        for i in invoices
        if i.gallons and i.plate and (i.plate, i.issued_on, i.total) not in known
    ]
