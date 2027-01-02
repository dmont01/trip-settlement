from pathlib import Path

import pytest

from scripts import start_android_app as starter


@pytest.fixture
def asked(monkeypatch):
    """What would be asked of the emulator, without having one."""
    made, answers = [], {"getprop": "1", "pm": "package:/data/app/base.apk"}

    def adb(sdk, *words):
        made.append(" ".join(words))
        return next((answer for word, answer in answers.items() if word in words), "")

    monkeypatch.setattr(starter, "adb", adb)
    monkeypatch.setattr(starter, "sdk_folder", lambda: Path("sdk"))
    monkeypatch.setattr(starter, "shows_private_data", lambda: True)
    monkeypatch.setattr(starter.time, "sleep", lambda _: None)
    monkeypatch.setattr(starter.subprocess, "Popen", lambda *a, **k: pytest.fail("a second emulator was opened"))
    return made, answers


def test_an_open_emulator_is_connected_and_shows_the_app(asked, monkeypatch, capsys):
    monkeypatch.setattr(starter, "port_in_use", lambda port=0: True)
    assert starter.main() == 0
    assert asked[0][-2:] == ["reverse tcp:8000 tcp:8000", f"shell am start -n {starter.APP}/.MainActivity"]
    assert "Aviso" not in capsys.readouterr().out


def test_it_warns_when_the_dashboard_is_closed(asked, monkeypatch, capsys):
    monkeypatch.setattr(starter, "port_in_use", lambda port=0: port == starter.EMULATOR_PORT)
    assert starter.main() == 0
    assert "el dashboard está cerrado" in capsys.readouterr().out


def test_problems_are_explained(asked, monkeypatch):
    monkeypatch.setattr(starter, "port_in_use", lambda port=0: True)
    asked[1]["pm"] = ""
    with pytest.raises(starter.StartError, match="no está instalada"):
        starter.main()
    asked[1]["getprop"] = ""
    with pytest.raises(starter.StartError, match="tardó demasiado"):
        starter.main()


def test_the_tools_are_where_android_studio_says(tmp_path):
    file = tmp_path / "local.properties"
    with pytest.raises(starter.StartError):
        starter.sdk_folder(file)
    file.write_text("# note\nsdk.dir=D\\:\\\\Some Folder\\\\Sdk\n", encoding="utf-8")
    assert starter.sdk_folder(file) == Path(r"D:\Some Folder\Sdk")
