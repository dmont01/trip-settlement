import subprocess

import pytest

from scripts import check_private_data as check

WORDS = ["anapena", "abc123"]


@pytest.mark.parametrize("line", ["Ana Peña", "ANA  PENA", "ana_pena.csv", "placa ABC-123"])
def test_finds_private_words_however_they_are_written(line):
    assert len(check.find_problems("a.py", f"ok\n{line}", WORDS)) == 1


def test_report_gives_the_line_but_not_the_word():
    [problem] = check.find_problems("a.py", "ok\nAna Peña", WORDS)
    assert "a.py, línea 2" in problem
    assert "Peña" not in problem


def test_ordinary_text_passes():
    assert check.find_problems("a.py", "Ana viajó a Cali\nabc 12", WORDS) == []


# Built in pieces: written whole, they would stop the commit of this file.
@pytest.mark.parametrize("secret", [
    "-----BEGIN " + "PRIVATE KEY-----",
    "robot@project" + ".iam.gserviceaccount.com",
    "AIza" + "x" * 35,
])
def test_finds_secrets(secret):
    assert "clave" in check.find_problems("a.py", secret, WORDS)[0]


@pytest.mark.parametrize("path, private", [
    ("data/private/trips.csv", True),
    ("credentials-old.json", True),
    ("docs/credentials.json", True),
    (".env", True),
    ("docs/abc-123.md", True),
    ("data/demo/trips.csv", False),
])
def test_private_paths(path, private):
    assert bool(check.check_path(path, WORDS)) is private


def test_reads_words_and_ignores_comments(tmp_path):
    path = tmp_path / "words.txt"
    path.write_text("# nombres\n\nAna Peña\n", encoding="utf-8")
    assert check.read_words(path) == ["anapena"]


@pytest.mark.parametrize("content", [None, "# nada\n", "nn\n"])
def test_a_missing_empty_or_too_short_list_is_an_error(tmp_path, content):
    path = tmp_path / "words.txt"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        check.read_words(path)


def test_checks_what_is_staged_not_what_is_on_disk(tmp_path, monkeypatch):
    words = tmp_path / "words.txt"
    words.write_text("Ana Peña", encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    monkeypatch.setattr(check, "WORDS_FILE", words)
    # During a commit, Git points these at the real repository.
    for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):
        monkeypatch.delenv(name, raising=False)
    subprocess.run(["git", "init", "-q"], check=True)
    note = repo / "año.txt"
    note.write_text("Ana Peña", encoding="utf-8")
    subprocess.run(["git", "add", "."], check=True)
    note.write_text("limpio", encoding="utf-8")
    assert check.main([]) == 1
    subprocess.run(["git", "add", "."], check=True)
    assert check.main([]) == 0


def test_checks_the_commit_message(tmp_path, monkeypatch):
    words = tmp_path / "words.txt"
    words.write_text("Ana Peña", encoding="utf-8")
    monkeypatch.setattr(check, "WORDS_FILE", words)
    message = tmp_path / "message"
    message.write_text("fix: viaje de ana peña", encoding="utf-8")
    assert check.main(["--message", str(message)]) == 1
