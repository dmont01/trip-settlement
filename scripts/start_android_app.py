"""Open the Android app in the emulator, connected to the dashboard of this computer.

Made for a desktop shortcut: it starts the emulator, waits for it, connects it and opens
the app. Messages are in Spanish because the user reads them.
"""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.start_dashboard import PORT, port_in_use, shows_private_data  # noqa: E402

AVD = "Medium_Phone_API_37.0"
EMULATOR_PORT = 5580  # LDPlayer uses 5554 and 5555
DEVICE = f"emulator-{EMULATOR_PORT}"
APP = "io.github.dmont01.tripsettlement"
WAIT = 180  # seconds for Android to start


class StartError(Exception):
    """Something is missing. The message tells the user what to do."""


def sdk_folder(properties: Path = ROOT / "android" / "local.properties") -> Path:
    """Where the Android tools are. Android Studio writes it there, as D\\:\\\\AndroidSDK."""
    if properties.exists():
        for line in properties.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "sdk.dir":
                return Path(value.strip().replace("\\:", ":").replace("\\\\", "\\"))
    raise StartError("Falta android/local.properties. Abre la carpeta «android» una vez en Android Studio.")


def adb(sdk: Path, *words: str) -> str:
    """Ask the emulator for something. Without an answer, an empty text."""
    command = [sdk / "platform-tools" / "adb.exe", "-s", DEVICE, *words]
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=30).stdout.strip()
    except subprocess.TimeoutExpired:
        return ""


def wait_for_android(sdk: Path, emulator: subprocess.Popen | None) -> None:
    for _ in range(WAIT // 2):
        if adb(sdk, "shell", "getprop", "sys.boot_completed") == "1":
            return
        if emulator and emulator.poll() is not None:
            raise StartError("El emulador se cerró antes de terminar de abrir.")
        time.sleep(2)
    raise StartError("El emulador tardó demasiado en abrir. Ciérralo e inténtalo de nuevo.")


def open_app(sdk: Path) -> None:
    if not adb(sdk, "shell", "pm", "path", APP):
        raise StartError("La app no está instalada en el emulador. Mira docs/android-emulator.md")
    # Every start of the emulator forgets this connection.
    adb(sdk, "reverse", f"tcp:{PORT}", f"tcp:{PORT}")
    adb(sdk, "shell", "am", "start", "-n", f"{APP}/.MainActivity")


def main() -> int:
    sdk = sdk_folder()
    if not (port_in_use() and shows_private_data()):
        print("Aviso: el dashboard está cerrado. La app mostrará los últimos datos guardados.")
        print("Para ver los actuales, abre «Trip Settlement» y pulsa «Reintentar» en la app.\n")
    emulator = None
    if not port_in_use(EMULATOR_PORT):
        print("Abriendo el emulador. Puede tardar un minuto.")
        command = [sdk / "emulator" / "emulator.exe", "-avd", AVD, "-port", str(EMULATOR_PORT), "-no-snapshot"]
        emulator = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wait_for_android(sdk, emulator)
    open_app(sdk)
    print("Listo: la app está abierta.")
    if emulator:
        print("Deja esta ventana abierta mientras la uses. Para terminar, cierra el emulador.")
        emulator.wait()
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except KeyboardInterrupt:
        code = 0
    except (StartError, OSError) as error:
        print(f"\nNo se pudo abrir la app: {error}")
        code = 1
    if code:
        input("\nPulsa Enter para cerrar esta ventana.")
    raise SystemExit(code)
