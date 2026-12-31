import io
import time
import zipfile
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from sparet import hub as hub_module
from sparet.config import Settings
from sparet.engine import GameError
from sparet.hub import clean_base_url
from sparet.main import create_app
from sparet.media import detect_type

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 20
WAV = b"RIFF\0\0\0\0WAVEfmt " + b"\0" * 20


@contextmanager
def running(settings):
    with TestClient(create_app(settings)) as client:
        client.screens = []
        try:
            yield client
        finally:
            # The test server waits for open sockets before it stops.
            for screen in client.screens:
                screen.context.__exit__(None, None, None)


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path, host_pin="123456", public_url="http://10.0.0.5:8000")


@pytest.fixture
def client(settings):
    with running(settings) as client:
        yield client


@pytest.fixture
def host(client):
    assert client.post("/api/host/login", json={"pin": "123456"}).status_code == 200
    return client


def upload(host, data):
    response = host.post("/api/media", files={"file": ("x", data)})
    assert response.status_code == 200, response.text
    return response.json()["name"]


def create(host, game):
    game_id = host.post("/api/games").json()["id"]
    body = game.model_dump() | {"id": game_id}
    body["rounds"][2]["questions"][0]["audio"] = upload(host, WAV)
    body["rounds"][3]["clues"][1]["image"] = upload(host, PNG)
    response = host.put(f"/api/games/{game_id}", json=body)
    assert response.json()["problems"] == [], response.text
    return game_id


class Screen:
    """A connected screen that remembers the latest view."""

    def __init__(self, client, role, token=None):
        self.context = client.websocket_connect("/ws")
        self.socket = self.context.__enter__()
        self.socket.send_json({"role": role, "token": token})
        self.view = self.socket.receive_json()["view"]
        client.screens.append(self)

    def wait(self, condition):
        while not condition(self.view):
            message = self.socket.receive_json()
            if message["type"] == "state":
                self.view = message["view"]
        return self.view

    def act(self, action, **fields):
        self.socket.send_json({"id": 1, "action": action, **fields})
        while True:
            message = self.socket.receive_json()
            if message["type"] == "state":
                self.view = message["view"]
            else:
                return message["error"]

    def next(self):
        step = self.view["step"]
        assert self.act("next", step=step) is None
        return self.wait(lambda view: view["step"] != step)


def join(client, pin, name):
    return client.post("/api/join", json={"pin": pin, "name": name}).json()["token"]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/games"),
        ("post", "/api/games"),
        ("get", "/api/games/x"),
        ("put", "/api/games/x"),
        ("delete", "/api/games/x"),
        ("get", "/api/games/x/export"),
        ("post", "/api/import"),
        ("post", "/api/media"),
        ("post", "/api/live"),
        ("delete", "/api/live"),
    ],
)
def test_host_endpoints_need_login(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_wrong_pin_and_logout(client):
    assert client.post("/api/host/login", json={"pin": "000000"}).status_code == 401
    client.post("/api/host/login", json={"pin": "123456"})
    assert client.get("/api/host/me").status_code == 200
    client.post("/api/host/logout")
    assert client.get("/api/host/me").status_code == 401


def test_host_socket_needs_login_and_same_origin(client):
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"role": "host"})
        assert socket.receive()["code"] == 4401
    with (
        pytest.raises(Exception),  # noqa: B017 - refused before it opens
        client.websocket_connect("/ws", headers={"origin": "http://evil.example"}),
    ):
        pass


def test_play_over_sockets_and_survive_a_restart(settings, game):
    with running(settings) as client:
        client.post("/api/host/login", json={"pin": "123456"})
        client.post("/api/live", json={"game_id": create(client, game)})
        host = Screen(client, "host")
        tv = Screen(client, "tv")
        assert tv.view["join_url"] == f"http://10.0.0.5:8000/play?pin={tv.view['pin']}"
        wrong = client.post("/api/join", json={"pin": "0000", "name": "X"})
        assert wrong.status_code == 400
        token_a = join(client, tv.view["pin"], "A")
        token_b = join(client, tv.view["pin"], "B")
        a, b = Screen(client, "team", token_a), Screen(client, "team", token_b)
        host.wait(
            lambda view: len(view["teams"]) == 2 and all(t["connected"] for t in view["teams"])
        )
        old_step = host.view["step"]
        host.next()
        assert "ändras" in host.act("next", step=old_step), "a double click moves one step only"
        host.next()
        assert a.act("brake") is None
        assert "hann före" in b.act("brake")
        a.wait(lambda view: view["phase"] == "braked")
        assert a.act("answer", step=a.view["step"], texts=["Goteborg"]) is None
        assert "kan inte styra" in tv.act("next", step="x")
        assert "gick fel" in a.act("next")

    with running(settings) as client:
        a = Screen(client, "team", token_a)
        assert a.view["phase"] == "clue"
        assert a.view["your_answers"] == ["Goteborg"]
        assert Screen(client, "team", "made-up").view is None


def test_question_closes_by_itself(host, game, monkeypatch):
    monkeypatch.setattr(hub_module, "DEADLINE_GRACE", 0.05)
    game.rounds = [game.rounds[1], *game.rounds]
    game.rounds[0].questions[0].seconds = 1
    body = game.model_dump()
    body["rounds"] = body["rounds"][:1]
    game_id = host.post("/api/games").json()["id"]
    host.put(f"/api/games/{game_id}", json=body | {"id": game_id})
    host.post("/api/live", json={"game_id": game_id})
    screen = Screen(host, "host")
    join(host, screen.view["pin"], "A")
    screen.wait(lambda view: view["teams"])
    screen.next()
    started = time.time()
    screen.next()
    screen.wait(lambda view: view["phase"] == "judging")
    assert 0.9 < time.time() - started < 3


def test_the_train_moves_on_by_itself(host, game, monkeypatch):
    monkeypatch.setattr(hub_module, "DEADLINE_GRACE", 0.05)
    game.rounds[3].seconds = 1
    body = game.model_dump()
    body["rounds"] = body["rounds"][3:]
    body["rounds"][0]["clues"][1] |= {"image": None, "text": "B"}
    game_id = host.post("/api/games").json()["id"]
    host.put(f"/api/games/{game_id}", json=body | {"id": game_id})
    host.post("/api/live", json={"game_id": game_id})
    screen = Screen(host, "host")
    join(host, screen.view["pin"], "A")
    screen.wait(lambda view: view["teams"])
    screen.next()
    started = time.time()
    screen.next()
    screen.wait(lambda view: view["clue"]["number"] == 2)
    assert 0.9 < time.time() - started < 3
    screen.wait(lambda view: view["phase"] == "judging")
    assert 1.9 < time.time() - started < 5


def test_export_and_import_make_an_independent_copy(host, game):
    game_id = create(host, game)
    archive = host.get(f"/api/games/{game_id}/export").content
    copy = host.post("/api/import", files={"file": ("x.zip", archive)}).json()
    assert copy["id"] != game_id
    original, imported = (host.get(f"/api/games/{i}").json() for i in (game_id, copy["id"]))
    assert imported["rounds"][0] == original["rounds"][0]
    old, new = (g["rounds"][2]["questions"][0]["audio"] for g in (original, imported))
    assert old != new
    assert host.get(f"/media/{new}").content == WAV


def test_bad_imports_are_refused(host, settings):
    def archive(files):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            for name, data in files.items():
                z.writestr(name, data)
        return buffer.getvalue()

    missing = '{"rounds":[{"kind":"city","clues":[{"points":1,"image":"' + "a" * 32 + '.png"}]}]}'
    before = set((settings.data_dir / "media").iterdir())
    for data in (
        b"nope",
        archive({"x": "y"}),
        archive({"game.json": "{"}),
        archive({"game.json": missing}),
    ):
        assert host.post("/api/import", files={"file": ("x", data)}).status_code == 400
    assert set((settings.data_dir / "media").iterdir()) == before


def test_only_images_and_sound_can_be_uploaded(host):
    for data in (b"<svg onload=alert(1)>", b"<html>", b""):
        assert host.post("/api/media", files={"file": ("x.png", data)}).status_code == 400
    assert host.get("/media/..%2Fsparet.db").status_code == 404


def test_detect_type():
    assert detect_type(PNG) == "png"
    assert detect_type(WAV) == "wav"
    assert detect_type(b"ID3\x04") == "mp3"
    assert detect_type(b"\xff\xfb\x90\x00") == "mp3"
    assert detect_type(b"\0\0\0\x20ftypM4A ") == "m4a"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("192.168.1.20", "http://192.168.1.20:8000"),
        ("192.168.1.20:9000/", "http://192.168.1.20:9000"),
        ("https://spel.example", "https://spel.example"),
        ("", None),
    ],
)
def test_base_url(typed, expected):
    assert clean_base_url(typed) == expected


def test_bad_base_url():
    for typed in ("javascript://x", "http://a:b@c", "http://x:99999"):
        with pytest.raises(GameError):
            clean_base_url(typed)


def test_host_is_told_when_a_phone_disappears(host, game):
    host.post("/api/live", json={"game_id": create(host, game)})
    screen = Screen(host, "host")
    phone = Screen(host, "team", join(host, screen.view["pin"], "A"))
    screen.wait(lambda view: view["teams"] and view["teams"][0]["connected"])
    phone.socket.close()
    screen.wait(lambda view: not view["teams"][0]["connected"])
