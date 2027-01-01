import base64
import json
from datetime import date, datetime

import pytest
import requests
from google.auth.exceptions import RefreshError

from web import gmail

DAY = date(2026, 12, 31)


def at(day, hour):
    return str(int(datetime(2026, 12, day, hour, tzinfo=gmail.COLOMBIA).timestamp() * 1000))


def encoded(content):
    return base64.urlsafe_b64encode(content).decode().rstrip("=")


def attachment(name, **body):
    return {"filename": name, "body": {"size": 10, **body}}


class FakeMail:
    """Answers like Gmail: a list, then each message, then its attachments."""

    def __init__(self, messages, status=200, error=None):
        self.messages, self.status, self.error, self.calls = messages, status, error, []

    def get(self, url, params, timeout):
        self.calls.append((url, params))
        if self.error:
            raise self.error
        rest = url.removeprefix(gmail.MESSAGES).strip("/").split("/")
        if rest == [""]:
            names = list(self.messages)
            page = int(params.get("pageToken", 0))
            body = {"messages": [{"id": names[page]}]} if names else {}
            if page + 1 < len(names):
                body["nextPageToken"] = str(page + 1)
        elif len(rest) == 1:
            body = self.messages[rest[0]]
        else:
            body = {"data": encoded(b"big " + rest[2].encode())}
        response = requests.Response()
        response.status_code = self.status
        response._content = json.dumps(body).encode()
        return response


def message(when, *parts):
    return {"internalDate": when, "payload": {"filename": "", "parts": [{"filename": "", "parts": list(parts)}]}}


def files(mail, start=DAY, end=DAY):
    return [(f.name, f.content) for f in gmail.find_files(mail, start, end)]


def test_finds_nested_files_in_every_page():
    mail = FakeMail({
        "a": message(at(31, 9), attachment("F.ZIP", attachmentId="x1"), attachment("logo.png", attachmentId="x2")),
        "b": message(at(31, 10), attachment("f.xml", data=encoded(b"<a>\xff?>"))),
    })
    assert files(mail) == [("F.ZIP", b"big x1"), ("f.xml", b"<a>\xff?>")]


def test_a_day_is_the_colombian_day():
    mail = FakeMail({})
    files(mail, date(2026, 12, 30), DAY)
    limits = [int(word.split(":")[1]) for word in mail.calls[0][1]["q"].split() if word[:3] in ("aft", "bef")]
    assert limits == [int(at(30, 0)) // 1000 - 1, int(at(31, 0)) // 1000 + 86_400 + 1]


def test_what_gmail_finds_is_not_filtered_again():
    """The date inside a message can be hours away from the one Gmail searches by."""
    assert len(files(FakeMail({"a": message(at(30, 17), attachment("a.xml", data=""))}))) == 1


def test_huge_files_are_not_downloaded():
    mail = FakeMail({"a": message(at(31, 9), attachment("a.zip", attachmentId="x", size=gmail.MAX_FILE + 1))})
    assert files(mail) == []
    assert len(mail.calls) == 2


def test_no_messages():
    assert files(FakeMail({})) == []


@pytest.mark.parametrize("mail, text", [
    (FakeMail({}, error=RefreshError("secret")), "Conectar Gmail"),
    (FakeMail({}, error=requests.ConnectionError("secret")), "Internet"),
    (FakeMail({}, status=403), "Gmail API"),
    (FakeMail({}, status=500), "500"),
])
def test_problems_are_explained_without_details(mail, text):
    with pytest.raises(gmail.GmailError, match=text) as error:
        files(mail)
    assert "secret" not in str(error.value)


LIMIT = {"error": {"errors": [{"reason": "rateLimitExceeded"}]}}


class BusyMail(FakeMail):
    """Says "too fast" to some of the calls, by their position."""

    def __init__(self, messages, busy, status=403):
        super().__init__(messages)
        self.busy, self.busy_status = busy, status

    def get(self, url, params, timeout):
        response = super().get(url, params, timeout)
        if len(self.calls) in self.busy:
            response.status_code = self.busy_status
            response._content = json.dumps(LIMIT).encode()
        return response


@pytest.mark.parametrize("status", [403, 429])
def test_when_google_asks_to_slow_down_it_waits_and_continues(monkeypatch, status):
    waits = []
    monkeypatch.setattr(gmail, "sleep", waits.append)
    messages = {key: message(at(31, 9), attachment(f"{key}.xml", data=encoded(b"x"))) for key in "ab"}
    assert len(files(BusyMail(messages, {3, 4}, status))) == 2
    assert waits == list(gmail.WAITS[:2])


def test_if_google_never_answers_the_limit_is_explained(monkeypatch):
    waits = []
    monkeypatch.setattr(gmail, "sleep", waits.append)
    with pytest.raises(gmail.GmailError, match="límite"):
        files(BusyMail({}, range(99)))
    assert sum(waits) > 60  # the limit is per minute


class FakeFlow:
    def __init__(self, error=None):
        self.error = error

    def __call__(self, path, scopes):
        assert scopes == ["https://www.googleapis.com/auth/gmail.readonly"]
        return self

    def run_local_server(self, **options):
        if self.error:
            raise self.error
        return self

    def to_json(self):
        return "{}"


def test_connecting_keeps_the_permission(tmp_path):
    assert gmail.state(tmp_path) == "off"
    (tmp_path / gmail.CLIENT).write_text("{}")
    assert gmail.state(tmp_path) == "ready"
    gmail.connect(tmp_path, 1, FakeFlow())
    assert gmail.state(tmp_path) == "on"


def test_each_account_has_its_own_permission(tmp_path):
    for account in gmail.ACCOUNTS:
        (tmp_path / gmail.account_file(gmail.CLIENT, account)).write_text("{}")
    gmail.connect(tmp_path, 2, FakeFlow())
    assert [gmail.state(tmp_path, n) for n in gmail.ACCOUNTS] == ["ready", "on"]


def test_a_cancelled_login_keeps_the_previous_permission(tmp_path):
    (tmp_path / gmail.TOKEN).write_text("old")
    with pytest.raises(gmail.GmailError) as error:
        gmail.connect(tmp_path, 1, FakeFlow(ValueError("secret")))
    assert "secret" not in str(error.value)
    assert (tmp_path / gmail.TOKEN).read_text() == "old"


def test_missing_files_are_explained(tmp_path):
    with pytest.raises(gmail.GmailError, match="gmail_client.json"):
        gmail.connect(tmp_path)
    with pytest.raises(gmail.GmailError, match="Conectar"):
        gmail.open_session(tmp_path)
