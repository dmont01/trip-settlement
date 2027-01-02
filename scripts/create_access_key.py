"""Create the key that the phone needs to read the real summary.

It is shown only once: the computer keeps a fingerprint, not the key. Running it again
replaces the key. Messages are in Spanish because the user reads them.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from web.access import FILE, create_key  # noqa: E402

PRIVATE = ROOT / "data" / "private"


def main(folder: Path = PRIVATE) -> int:
    if not folder.is_dir():
        print("Falta la carpeta data/private/. Mira docs/google-sheets.md")
        return 1
    if (folder / FILE).exists():
        print("Ya hay una clave. Si creas otra, la anterior deja de funcionar.")
        if input("Escribe «si» para reemplazarla: ").strip().lower() not in ("si", "sí"):
            print("No cambió nada.")
            return 0
    print(f"\nTu clave de acceso:\n\n    {create_key(folder)}\n")
    print("Guárdala en un lugar seguro: no se vuelve a mostrar. No la compartas ni la subas a GitHub.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
