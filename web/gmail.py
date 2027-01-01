"""Bring the electronic invoices from Gmail, only when the user asks for it.

The permission is read-only: this app cannot send, change or delete mail. Nothing of
a message is kept, only the .zip and .xml files it carries, and only to read them.
"""

import base64
import binascii
import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from time import sleep
from urllib.parse import quote

import requests
from google.auth.exceptions import GoogleAuthError, RefreshError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from web.gps import COLOMBIA

READ_ONLY = ["https://www.googleapis.com/auth/gmail.readonly"]
MESSAGES = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
CLIENT = "gmail_client.json"  # downloaded from Google: says which app is asking
TOKEN = "gmail_token.json"  # the permission the user gave; works like a password
MAX_FILE = 10_000_000  # bytes
LOGIN_SECONDS = 180
# Google allows about 75 messages with an invoice per minute. Past that it refuses, and
# the minute has to go by.
WAITS = (10, 20, 40)
TOO_FAST = {"rateLimitExceeded", "userRateLimitExceeded"}


class GmailError(Exception):
    """Gmail could not be read. The message never includes the permission."""


@dataclass(frozen=True)
class MailFile:
    name: str
    content: bytes


def state(folder: Path) -> str:
    """"off" until the user sets it up, then "ready" to log in, then "on"."""
    if not (folder / CLIENT).exists():
        return "off"
    return "on" if (folder / TOKEN).exists() else "ready"


def connect(folder: Path, flow_from=InstalledAppFlow.from_client_secrets_file) -> None:
    """Open Google's own page so the user gives permission. The app never sees the password."""
    try:
        flow = flow_from(folder / CLIENT, READ_ONLY)
    except (OSError, ValueError):
        raise GmailError(f"Falta {CLIENT} o no es válido. Mira docs/gmail.md") from None
    try:
        credentials = flow.run_local_server(
            port=0, timeout_seconds=LOGIN_SECONDS, authorization_prompt_message="",
            success_message="Listo. Ya puedes cerrar esta ventana y volver a la app.")
    except Exception:  # Cancelled, too slow or refused; the details can hold secrets.
        raise GmailError("No se completó el permiso de Gmail. Inténtalo de nuevo.") from None
    temporary = folder / (TOKEN + ".tmp")
    temporary.write_text(credentials.to_json(), encoding="utf-8")
    temporary.replace(folder / TOKEN)


def open_session(folder: Path) -> AuthorizedSession:
    try:
        return AuthorizedSession(Credentials.from_authorized_user_file(folder / TOKEN, READ_ONLY))
    except (OSError, ValueError, GoogleAuthError):
        raise GmailError("Gmail no está conectado. Pulsa «Conectar Gmail».") from None


def _too_fast(response) -> bool:
    if response.status_code == 429:
        return True
    try:
        errors = response.json()["error"]["errors"]
        return response.status_code == 403 and any(e["reason"] in TOO_FAST for e in errors)
    except (ValueError, KeyError, TypeError):
        return False


def _get(session, url: str, **params) -> dict:
    try:
        response = session.get(url, params=params, timeout=30)
        for seconds in WAITS:
            if not _too_fast(response):
                break
            sleep(seconds)
            response = session.get(url, params=params, timeout=30)
        if response.ok:
            return response.json()
    except RefreshError:
        raise GmailError("El permiso de Gmail venció o se retiró. Pulsa «Conectar Gmail».") from None
    except (GoogleAuthError, requests.RequestException, json.JSONDecodeError):
        raise GmailError("No se pudo leer Gmail: revisa tu conexión a Internet.") from None
    if _too_fast(response):
        raise GmailError("Gmail llegó a su límite por minuto. Espera un momento y repite la búsqueda.")
    if response.status_code == 403:
        raise GmailError("Google no dio permiso: habilita Gmail API y acepta la lectura del correo.")
    raise GmailError(f"Gmail respondió con un error ({response.status_code}).")


def _parts(part: dict) -> Iterator[dict]:
    yield part
    for child in part.get("parts", []):
        yield from _parts(child)


def _decode(data: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    except (binascii.Error, ValueError):
        raise GmailError("Gmail entregó un archivo dañado.") from None


def find_files(session, start: date, end: date) -> Iterator[MailFile]:
    """The .zip and .xml files received from `start` to `end`, both days included."""
    # Gmail reads plain dates in California time, so exact seconds are sent instead.
    first = int(datetime.combine(start, time(), COLOMBIA).timestamp())
    after = int(datetime.combine(end + timedelta(days=1), time(), COLOMBIA).timestamp())
    search = {"q": f"{{filename:zip filename:xml}} after:{first - 1} before:{after + 1}", "maxResults": 100}
    found, page = [], {}
    while True:
        answer = _get(session, MESSAGES, **search, **page)
        found += answer.get("messages", [])
        if not answer.get("nextPageToken"):
            break
        page = {"pageToken": answer["nextPageToken"]}
    for item in found:
        url = f"{MESSAGES}/{quote(item['id'], safe='')}"
        message = _get(session, url, format="full")
        if not first <= int(message["internalDate"]) // 1000 < after:
            continue
        for part in _parts(message.get("payload", {})):
            name, body = part.get("filename", ""), part.get("body", {})
            if not name.lower().endswith((".zip", ".xml")) or body.get("size", 0) > MAX_FILE:
                continue
            data = body.get("data")
            if data is None and "attachmentId" in body:
                data = _get(session, f"{url}/attachments/{quote(body['attachmentId'], safe='')}").get("data")
            yield MailFile(name, _decode(data or ""))
