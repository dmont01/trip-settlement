"""Start the dashboard with the private data and open it in the browser.

Made for a desktop shortcut: the server lives in this window and stops when it closes.
Messages are in Spanish because the user reads them.
"""

import json
import os
import socket
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parent.parent
HOST, PORT = "127.0.0.1", 8000
URL = f"http://{HOST}:{PORT}"


def port_in_use(port: int = PORT) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex((HOST, port)) == 0


def shows_private_data(url: str = URL) -> bool:
    """Whether this dashboard, and not the demo or another program, answers there."""
    try:
        with urllib.request.urlopen(f"{url}/api/source", timeout=5) as response:
            return json.load(response)["demo"] is False
    except (OSError, ValueError, KeyError, TypeError):
        return False


def open_when_ready() -> None:
    for _ in range(60):
        if port_in_use():
            webbrowser.open(URL)
            return
        time.sleep(0.5)


def main() -> int:
    if port_in_use():
        if shows_private_data():
            print("El dashboard ya estaba abierto.")
            webbrowser.open(URL)
            return 0
        print(f"Otro programa, o la demo, ya usa {URL}. Ciérralo e inténtalo de nuevo.")
        return 1
    os.environ["TRIP_DATA"] = "private"
    print("Abriendo el dashboard con tus datos reales.")
    print("Deja esta ventana abierta mientras lo uses. Para apagarlo, ciérrala.\n")
    threading.Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("web.app:app", host=HOST, port=PORT, app_dir=str(ROOT), log_level="warning")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except KeyboardInterrupt:
        code = 0
    except (Exception, SystemExit) as error:
        print(f"\nNo se pudo abrir el dashboard: {error}")
        code = 1
    if code:
        input("\nPulsa Enter para cerrar esta ventana.")
    raise SystemExit(code)
