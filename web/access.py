"""Who can read the real data: this computer, or a phone that sends the access key.

The dashboard only listens on this computer. A private tunnel can bring requests from
the phone: those need the key and can only read the summary and the records of each day.
"""

import hashlib
import re
import secrets
from pathlib import Path

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

FILE = "access_key.sha256"
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # without I, O, 0 and 1, easy to confuse
GROUPS, GROUP_SIZE = 6, 4  # 24 characters: 120 random bits, impossible to guess

THIS_COMPUTER = {"127.0.0.1", "localhost"}
TUNNEL_HEADERS = ("x-forwarded-", "forwarded", "tailscale-")
SUMMARY_PATHS = re.compile(r"/api/(source|days?|periods|periods/\d{4}-\d{2}-\d{2}/summary)")


def _fingerprint(key: str) -> str:
    """The key cannot be recovered from this. Hyphens, spaces and case do not matter."""
    plain = "".join(char for char in key.upper() if char.isalnum())
    return hashlib.sha256(plain.encode()).hexdigest()


def create_key(folder: Path) -> str:
    """Make a new key and save only its fingerprint. The previous key stops working."""
    key = "-".join("".join(secrets.choice(LETTERS) for _ in range(GROUP_SIZE)) for _ in range(GROUPS))
    (folder / FILE).write_text(_fingerprint(key), encoding="ascii")
    return key


def is_valid(key: str, folder: Path) -> bool:
    """Read the file each time, so a new or deleted key counts at once. No file: nobody enters."""
    try:
        saved = (folder / FILE).read_bytes().strip()
    except OSError:
        return False
    return secrets.compare_digest(_fingerprint(key).encode(), saved)


def from_this_computer(headers: Headers) -> bool:
    """Both must hold. Any doubt means it comes from outside, and then it needs the key."""
    host = headers.get("host", "").rsplit(":", 1)[0].lower()
    return host in THIS_COMPUTER and not any(name.startswith(TUNNEL_HEADERS) for name in headers.keys())


class RequireKey:
    """Stands before the whole app, so a new route is closed from outside by default."""

    def __init__(self, app, folder: Path):
        self.app, self.folder = app, folder

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        if from_this_computer(headers):
            return await self.app(scope, receive, send)
        kind, _, key = headers.get("authorization", "").partition(" ")
        if kind.lower() != "bearer" or not is_valid(key, self.folder):
            refusal = JSONResponse({"detail": ["Falta la clave de acceso o no es válida"]}, status_code=401)
        elif scope.get("method") != "GET" or not SUMMARY_PATHS.fullmatch(scope["path"]):
            refusal = JSONResponse({"detail": ["Con la clave solo se puede ver el resumen"]}, status_code=403)
        else:
            return await self.app(scope, receive, send)
        await refusal(scope, receive, send)
