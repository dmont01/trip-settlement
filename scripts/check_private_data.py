"""Stop a commit that contains private data. Git runs it through .githooks/.

Without arguments it checks the files about to be committed; with --message FILE,
the commit message. The private words are in data/private/private-words.txt, which
is never uploaded. Reports say where the problem is, without repeating the word.
"""

import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORDS_FILE = ROOT / "data" / "private" / "private-words.txt"
MIN_LENGTH = 5  # shorter words would match ordinary text

PRIVATE_PATH = re.compile(r"(^|/)(data/private/|credentials[^/]*\.json$|\.env$)", re.I)
SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|[\w-]+@[\w-]+\.iam\.gserviceaccount\.com"
    r"|AIza[\w-]{30,}|GOCSPX-[\w-]{20,}|ya29\.[\w-]{20,}"
)


def compact(text: str) -> str:
    """Only lowercase letters and digits, so "Ana-Peña" and "ana pena" are equal."""
    plain = unicodedata.normalize("NFKD", text).lower()
    return "".join(char for char in plain if char.isalnum())


def read_words(path: Path) -> list[str]:
    if not path.exists():
        raise ValueError("Falta la lista data/private/private-words.txt.")
    words = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        word = compact(line)
        if len(word) < MIN_LENGTH:
            raise ValueError(
                f"private-words.txt, línea {number}: usa al menos {MIN_LENGTH} letras o números."
            )
        words.append(word)
    if not words:
        raise ValueError("La lista private-words.txt está vacía.")
    return words


def find_problems(name: str, text: str, words: list[str]) -> list[str]:
    problems = []
    for number, line in enumerate(text.splitlines(), 1):
        if SECRET.search(line):
            problems.append(f"{name}, línea {number}: parece una clave o credencial")
        plain = compact(line)
        if any(word in plain for word in words):
            problems.append(f"{name}, línea {number}: contiene una palabra de tu lista privada")
    return problems


def check_path(path: str, words: list[str]) -> list[str]:
    if PRIVATE_PATH.search(path):
        return [f"{path}: este archivo es privado"]
    if any(word in compact(path) for word in words):
        return ["El nombre de un archivo contiene una palabra de tu lista privada"]
    return []


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def check_staged(words: list[str]) -> list[str]:
    """Check what will be committed, which can differ from the file on disk."""
    names = git("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=d", "-z")
    problems = []
    for path in names.decode("utf-8").split("\0"):
        if not path:
            continue
        bad_path = check_path(path, words)
        text = "" if bad_path else git("show", f":{path}").decode("utf-8", "replace")
        problems += bad_path or find_problems(path, text, words)
    return problems


def main(args: list[str]) -> int:
    try:
        words = read_words(WORDS_FILE)
        if args[:1] == ["--message"]:
            text = Path(args[1]).read_text(encoding="utf-8", errors="replace")
            problems = find_problems("Mensaje del commit", text, words)
        else:
            problems = check_staged(words)
    except ValueError as error:
        problems = [str(error)]
    if problems:
        print("Commit detenido: revisa los datos privados.", file=sys.stderr)
        for problem in problems:
            print(f"- {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
