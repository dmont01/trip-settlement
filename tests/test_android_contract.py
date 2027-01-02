"""The Android tests read saved answers of the demo. This keeps them equal to the real ones.

If this fails after a change on purpose, save them again with:
.venv\\Scripts\\python -m tests.test_android_contract
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from web.app import app

FOLDER = Path(__file__).resolve().parent.parent / "android/app/src/test/resources"
client = TestClient(app)


def demo_answers() -> dict:
    answers = {"source.json": client.get("/api/source").json(), "day.json": client.get("/api/day").json()}
    answers["days.json"] = client.get("/api/days?start=2026-12-09&end=2026-12-12").json()
    for by in ("fortnight", "month"):
        periods = client.get(f"/api/periods?by={by}").json()
        answers[f"periods-{by}.json"] = periods
        answers[f"summary-{by}.json"] = client.get(f"/api/periods/{periods[-1]['start']}/summary?by={by}").json()
    return answers


def test_the_saved_answers_are_the_ones_the_demo_gives():
    for name, answer in demo_answers().items():
        assert json.loads((FOLDER / name).read_text(encoding="utf-8")) == answer, name


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name, answer in demo_answers().items():
        text = json.dumps(answer, ensure_ascii=False, indent=2)
        (FOLDER / name).write_text(text + "\n", encoding="utf-8", newline="\n")
